from odoo import fields, models
from odoo.exceptions import AccessError, UserError

ADMIN = 'school_management.group_school_admin'
STAFF = 'school_management.group_school_admin,school_management.group_school_secretary,school_management.group_school_teacher'

class SchoolTeacher(models.Model):
    _name = 'school.teacher'
    _description = 'Enseignant'
    _order = 'name'
    _user_uniq = models.Constraint('UNIQUE(user_id)', 'Ce compte est déjà lié à un enseignant.')
    name = fields.Char('Nom complet', required=True)
    email = fields.Char('E-mail', required=True)
    phone = fields.Char('Téléphone', groups=STAFF)
    specialty = fields.Char('Spécialité')
    department_id = fields.Many2one('school.department', 'Département')
    user_id = fields.Many2one('res.users', 'Compte Odoo', copy=False)
    assignment_ids = fields.One2many('school.teaching.assignment', 'teacher_id', 'Affectations')
    active = fields.Boolean(default=True)

    def action_create_user(self):
        if not self.env.user.has_group(ADMIN):
            raise AccessError("Réservé à l'administration.")
        group = self.env.ref('school_management.group_school_teacher')
        home = self.env.ref('school_management.action_dashboard_teacher')
        for teacher in self:
            if teacher.user_id:
                raise UserError("Un compte existe déjà.")
            teacher.user_id = self.env['res.users'].sudo().create({
                'name': teacher.name,
                'login': teacher.email,
                'email': teacher.email,
                'group_ids': [(6, 0, [group.id])],
                'action_id': home.id,
            })
