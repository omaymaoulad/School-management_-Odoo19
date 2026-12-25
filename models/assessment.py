from odoo import api, fields, models
from odoo.exceptions import ValidationError


class SchoolAssessment(models.Model):
    """Composante de la note d'un module (CC, examen final, TP...)."""
    _name = 'school.assessment'
    _description = 'Évaluation'
    _weight_range = models.Constraint('CHECK(weight > 0 AND weight <= 1)',
                                          'Le coefficient doit être compris entre 0 et 1.')
    name = fields.Char('Nom', required=True)
    module_id = fields.Many2one('school.module', 'Module', required=True, ondelete='cascade')
    assessment_type = fields.Selection([
        ('cc', 'Contrôle continu'),
        ('final', 'Examen final'),
        ('tp', 'Travaux pratiques'),
        ('project', 'Projet'),
    ], 'Type', required=True, default='cc')
    weight = fields.Float('Coefficient', required=True, help='Exemple : 0.4 pour 40 %')

    @api.constrains('weight', 'module_id')
    def _check_module_total(self):
        self.module_id._check_weights()