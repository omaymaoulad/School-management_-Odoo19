from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

ADMIN = 'school_management.group_school_admin'

class SchoolEnrollment(models.Model):
    _name = 'school.enrollment'
    _description = 'Inscription'
    _inherit = ['mail.thread']
    _order = 'year_id desc, student_id'
    _rec_name = 'student_id'
    _student_year_uniq = models.Constraint('UNIQUE(student_id, year_id)',
                                               'Cet étudiant est déjà inscrit pour cette année.')
    
    student_id = fields.Many2one('school.student', 'Étudiant', required=True, ondelete='restrict')
    year_id = fields.Many2one('school.academic.year', 'Année', required=True)
    program_id = fields.Many2one('school.program', 'Filière', required=True)
    level_id = fields.Many2one('school.level', 'Niveau', required=True)
    class_id = fields.Many2one('school.class', 'Classe', required=True, tracking=True,
                               domain="[('program_id', '=', program_id), ('level_id', '=', level_id)]")
    module_ids = fields.Many2many('school.module', string='Modules',
                                  compute='_compute_modules', store=True, readonly=False)
    enrollment_type = fields.Selection([('new', 'Inscription'), ('re', 'Réinscription')],
                                       'Type', default='new', required=True)
    state = fields.Selection([
        ('pending', 'En attente'),
        ('validated', 'Validée'),
        ('refused', 'Refusée'),
    ], 'Statut', default='pending', required=True, tracking=True, copy=False)
    enrollment_count = fields.Integer(
        string="Nombre d'inscriptions",
        default=1,
        readonly=True,
        aggregator="sum"
    )

    @api.depends('program_id', 'level_id')
    def _compute_modules(self):
        for rec in self:
            rec.module_ids = self.env['school.module'].search([
                ('program_id', '=', rec.program_id.id),
                ('level_id', '=', rec.level_id.id),
            ])

    @api.constrains('class_id', 'program_id', 'level_id')
    def _check_class(self):
        for rec in self:
            if rec.class_id.program_id != rec.program_id or rec.class_id.level_id != rec.level_id:
                raise ValidationError("La classe ne correspond pas à la filière et au niveau.")

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        staff = (self.env.ref(ADMIN).sudo().all_user_ids
                 | self.env.ref('school_management.group_school_secretary').sudo().all_user_ids)
        for rec in records:
            self.env['school.notification']._notify(
                staff, 'Inscription à valider', rec.student_id.name, 'enrollment')
        return records

    def _set_state(self, state):
        if not self.env.user.has_group(ADMIN):
            raise AccessError("Seule l'administration traite les inscriptions.")
        for rec in self:
            if rec.state != 'pending':
                raise UserError("Seule une inscription en attente peut être traitée.")
        self.write({'state': state})

    def action_validate(self):
        for rec in self:
            count = self.search_count([('class_id', '=', rec.class_id.id),
                                       ('year_id', '=', rec.year_id.id),
                                       ('state', '=', 'validated')])
            if count >= rec.class_id.capacity:
                raise UserError("La classe %s est complète." % rec.class_id.name)
            rec._set_state('validated')

    def action_refuse(self):
        self._set_state('refused')

    def action_reset(self):
        if not self.env.user.has_group(ADMIN):
            raise AccessError("Réservé à l'administration.")
        self.write({'state': 'pending'})