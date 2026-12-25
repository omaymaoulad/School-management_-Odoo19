from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import float_compare

class SchoolModule(models.Model):
    _name = 'school.module'
    _description = 'Module'
    _order = 'code'
    _code_uniq = models.Constraint('UNIQUE(code)', 'Ce code de module existe déjà.')
    name = fields.Char('Intitulé', required=True)
    code = fields.Char('Code', required=True)
    program_id = fields.Many2one('school.program', 'Filière', required=True)
    level_id = fields.Many2one('school.level', 'Niveau', required=True)
    hours = fields.Integer('Volume horaire', default=30)
    assessment_ids = fields.One2many('school.assessment', 'module_id', 'Évaluations')
    assignment_ids = fields.One2many('school.teaching.assignment', 'module_id', 'Affectations')

    @api.constrains('assessment_ids')
    def _check_weights(self):
        for module in self:
            total = sum(module.assessment_ids.mapped('weight'))
            if float_compare(total, 1.0, precision_digits=2) > 0:
                raise ValidationError("La somme des coefficients d'un module ne doit pas dépasser 1.")
