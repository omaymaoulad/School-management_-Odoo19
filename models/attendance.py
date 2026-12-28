from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

ADMIN = 'school_management.group_school_admin'
class SchoolAttendance(models.Model):
    _name = 'school.attendance'
    _description = 'Présence / absence'
    _order = 'date desc, student_id'

    session_id = fields.Many2one('school.session', 'Séance', required=True, ondelete='cascade')
    student_id = fields.Many2one('school.student', 'Étudiant', required=True, ondelete='restrict')
    module_id = fields.Many2one(related='session_id.module_id', store=True)
    class_id = fields.Many2one(related='session_id.class_id', store=True)
    year_id = fields.Many2one(related='session_id.year_id', store=True)
    date = fields.Date(related='session_id.date', store=True)
    status = fields.Selection([('present', 'Présent'), ('absent', 'Absent'), ('late', 'En retard')],
                              'Présence', default='present', required=True)
    justification_ids = fields.One2many('school.justification', 'attendance_id', 'Justifications')
    attendance_count = fields.Integer(
        string="Nombre de présences",
        default=1,
        readonly=True,
        aggregator="sum"
    )
    justification_state = fields.Selection([
        ('none', 'Non justifiée'),
        ('pending', 'En cours'),
        ('accepted', 'Justifiée'),
        ('refused', 'Refusée'),
    ], 'Justification', compute='_compute_justification_state', store=True, compute_sudo=True)

    _uniq = models.Constraint('UNIQUE(session_id, student_id)',
                              "La présence de cet étudiant est déjà enregistrée.")

    @api.depends('justification_ids.state')
    def _compute_justification_state(self):
        for rec in self:
            states = rec.justification_ids.mapped('state')
            if 'accepted' in states:
                rec.justification_state = 'accepted'
            elif 'submitted' in states:
                rec.justification_state = 'pending'
            elif 'refused' in states:
                rec.justification_state = 'refused'
            else:
                rec.justification_state = 'none'

    @api.depends('student_id.name', 'module_id.name', 'date')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s - %s - %s' % (rec.student_id.matricule or '',rec.module_id.name or '',rec.date or '')
    @api.constrains('session_id', 'student_id')
    def _check_student(self):
        for rec in self:
            if rec.student_id not in rec.session_id.sudo().assignment_id._get_students():
                raise ValidationError("%s n'est pas inscrit à ce module." % rec.student_id.name)

    def _check_open(self):
        """Après clôture de l'appel, seule l'administration peut corriger."""
        if self.env.su or self.env.user.has_group(ADMIN):
            return
        if any(rec.session_id.state == 'done' for rec in self):
            raise AccessError("L'appel de cette séance est clôturé.")

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._check_open()
        self.env['school.absence.alert']._refresh(records)
        return records

    def write(self, vals):
        if not self.env.su and not self.env.user.has_group(ADMIN) and {'session_id', 'student_id'} & set(vals):
            raise AccessError("La séance et l'étudiant ne sont pas modifiables.")
        self._check_open()
        result = super().write(vals)
        self.env['school.absence.alert']._refresh(self)
        return result

    def action_justify(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Justifier une absence',
            'res_model': 'school.justification',
            'view_mode': 'form',
            'context': {'default_attendance_id': self.id},
        }