from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

ADMIN = 'school_management.group_school_admin'
SECRETARY = 'school_management.group_school_secretary'
# Champs sensibles : invisibles pour les enseignants
PRIVATE = ('school_management.group_school_admin,school_management.group_school_secretary,'
           'school_management.group_school_student')


class SchoolStudent(models.Model):
    _matricule_uniq = models.Constraint('UNIQUE(matricule)', 'Ce matricule existe déjà.')
    _user_uniq = models.Constraint('UNIQUE(user_id)', 'Ce compte est déjà lié à un étudiant.')
    name = fields.Char('Nom complet', required=True)
    matricule = fields.Char('Matricule', readonly=True, copy=False, default='Nouveau')
    email = fields.Char('E-mail', required=True)
    phone = fields.Char('Téléphone', groups=PRIVATE)
    national_id = fields.Char('CIN', groups=PRIVATE)
    birth_date = fields.Date('Date de naissance', groups=PRIVATE)
    address = fields.Text('Adresse', groups=PRIVATE)
    user_id = fields.Many2one('res.users', 'Compte Odoo', copy=False)
    active = fields.Boolean(default=True)

    # Dossier administratif
    has_id_copy = fields.Boolean('Copie de la CIN', groups=PRIVATE)
    has_diploma = fields.Boolean('Diplôme', groups=PRIVATE)
    has_photo = fields.Boolean('Photos', groups=PRIVATE)
    file_complete = fields.Boolean('Dossier complet', compute='_compute_file_complete',
                                   store=True, compute_sudo=True)
    file_checked_by = fields.Many2one('res.users', 'Contrôlé par', readonly=True, copy=False, groups=PRIVATE)

    enrollment_ids = fields.One2many('school.enrollment', 'student_id', 'Inscriptions')
    class_id = fields.Many2one('school.class', 'Classe actuelle', compute='_compute_class',
                               store=True, compute_sudo=True, index=True)
    attendance_ids = fields.One2many('school.attendance', 'student_id', 'Présences')
    absence_total = fields.Integer('Absences', compute='_compute_absences')
    absence_justified = fields.Integer('Justifiées', compute='_compute_absences')
    absence_unjustified = fields.Integer('Non justifiées', compute='_compute_absences')
    absence_rate = fields.Float("Taux d'absence (%)", compute='_compute_absences', digits=(5, 1))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('matricule', 'Nouveau') == 'Nouveau':
                vals['matricule'] = self.env['ir.sequence'].next_by_code('school.student') or 'Nouveau'
        return super().create(vals_list)

    @api.depends('has_id_copy', 'has_diploma', 'has_photo')
    def _compute_file_complete(self):
        for student in self:
            student.file_complete = student.has_id_copy and student.has_diploma and student.has_photo

    @api.depends('enrollment_ids.state', 'enrollment_ids.class_id', 'enrollment_ids.year_id.date_start')
    def _compute_class(self):
        for student in self:
            valid = student.enrollment_ids.filtered(lambda e: e.state == 'validated')
            latest = valid.sorted(lambda e: e.year_id.date_start)[-1:]
            student.class_id = latest.class_id

    @api.depends_context('uid')
    @api.depends('attendance_ids.status', 'attendance_ids.justification_state')
    def _compute_absences(self):
        for student in self:
            absences = student.attendance_ids.filtered(lambda a: a.status == 'absent')
            justified = absences.filtered(lambda a: a.justification_state == 'accepted')
            total = len(student.attendance_ids)
            student.absence_rate = 100 * len(absences) / total if total else 0
            student.absence_total = len(absences)
            student.absence_justified = len(justified)
            student.absence_unjustified = len(absences) - len(justified)

    def action_create_user(self):
        if not self.env.user.has_group(ADMIN):
            raise AccessError("Réservé à l'administration.")
        group = self.env.ref('school_management.group_school_student')
        home = self.env.ref('school_management.action_dashboard_student')
        for student in self:
            if student.user_id:
                raise UserError("Un compte existe déjà.")
            student.user_id = self.env['res.users'].sudo().create({
                'name': student.name,
                'login': student.email,
                'email': student.email,
                'group_ids': [(6, 0, [group.id])],
                'action_id': home.id,
            })

    def action_check_file(self):
        """Le secrétaire a un accès en lecture : ce bouton est sa seule écriture."""
        user = self.env.user
        if not (user.has_group(SECRETARY) or user.has_group(ADMIN)):
            raise AccessError("Action non autorisée.")
        self.check_access('read')
        for student in self:
            if not student.file_complete:
                raise UserError("Le dossier de %s est incomplet." % student.name)
        self.sudo().write({'file_checked_by': user.id})