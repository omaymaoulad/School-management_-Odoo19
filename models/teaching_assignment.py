from odoo import api, fields, models
from odoo.exceptions import ValidationError


class SchoolTeachingAssignment(models.Model):
    _name = 'school.teaching.assignment'
    _description = "Affectation d'un enseignant"
    _order = 'year_id desc, class_id'
    _uniq = models.Constraint('UNIQUE(teacher_id, module_id, class_id, year_id)',
                                  'Cette affectation existe déjà.')
    teacher_id = fields.Many2one('school.teacher', 'Enseignant', required=True, ondelete='restrict')
    module_id = fields.Many2one('school.module', 'Module', required=True, ondelete='restrict')
    class_id = fields.Many2one('school.class', 'Classe', required=True, ondelete='restrict')
    year_id = fields.Many2one('school.academic.year', 'Année', required=True,
                              default=lambda s: s.env['school.academic.year'].search(
                                  [('is_current', '=', True)], limit=1))

    @api.depends('module_id.name', 'class_id.name', 'year_id.name')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s - %s (%s)' % (rec.module_id.name, rec.class_id.name, rec.year_id.name)

    @api.constrains('module_id', 'class_id')
    def _check_consistency(self):
        for rec in self:
            if (rec.module_id.program_id != rec.class_id.program_id
                    or rec.module_id.level_id != rec.class_id.level_id):
                raise ValidationError("Le module et la classe doivent avoir la même filière et le même niveau.")

    def _get_students(self):
        self.ensure_one()
        self.env['school.enrollment'].flush_model()
        enrollments = self.env['school.enrollment'].sudo().search([
            ('class_id', '=', self.class_id.id),
            ('year_id', '=', self.year_id.id),
            ('module_ids', 'in', self.module_id.ids),
            ('state', '=', 'validated'),
        ])
        return self.env['school.student'].browse(enrollments.student_id.ids)
