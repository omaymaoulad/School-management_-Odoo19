from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

ADMIN = 'school_management.group_school_admin'


class SchoolGrade(models.Model):
    _name = 'school.grade'
    _description = 'Note'
    _order = 'exam_id, student_id'

    exam_id = fields.Many2one('school.exam', 'Examen', required=True, ondelete='cascade')
    student_id = fields.Many2one('school.student', 'Étudiant', required=True, ondelete='restrict')
    module_id = fields.Many2one(related='exam_id.module_id', store=True)
    class_id = fields.Many2one(related='exam_id.class_id', store=True)
    state = fields.Selection(related='exam_id.state', store=True)
    score = fields.Float('Note / 20')
    is_graded = fields.Boolean('Saisie')
    comment = fields.Char('Remarque')

    _uniq = models.Constraint('UNIQUE(exam_id, student_id)', 'Une note existe déjà pour cet étudiant.')
    _score_range = models.Constraint('CHECK(score >= 0 AND score <= 20)',
                                     'La note doit être entre 0 et 20.')

    @api.constrains('exam_id', 'student_id')
    def _check_student(self):
        for rec in self:
            if rec.student_id not in rec.exam_id.sudo().assignment_id._get_students():
                raise ValidationError("%s n'est pas inscrit à ce module." % rec.student_id.name)

    def _check_editable(self):
        if self.env.su:
            return
        for grade in self:
            if grade.exam_id.schedule_state != 'approved':
                raise AccessError("La programmation de l'examen n'est pas validée.")
            if grade.exam_id.state != 'draft':
                raise AccessError("Les notes sont verrouillées après leur transmission.")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'score' in vals:
                vals['is_graded'] = True
        records = super().create(vals_list)
        records._check_editable()
        return records

    def write(self, vals):
        if not self.env.su and not self.env.user.has_group(ADMIN) and {'exam_id', 'student_id'} & set(vals):
            raise AccessError("L'examen et l'étudiant ne sont pas modifiables.")
        self._check_editable()
        if 'score' in vals:
            vals = dict(vals, is_graded=True)
        return super().write(vals)

    def unlink(self):
        self._check_editable()
        return super().unlink()