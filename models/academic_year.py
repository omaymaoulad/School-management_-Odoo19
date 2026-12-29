from odoo import api, fields, models
from odoo.exceptions import ValidationError

class SchoolAcademicYear(models.Model):
    _name = 'school.academic.year'
    _description = 'Année universitaire'
    _order = 'date_start desc'
    _name_uniq = models.Constraint('UNIQUE(name)', 'Cette année existe déjà.')
    
    name = fields.Char('Nom', required=True, help='Exemple : 2026-2027')
    date_start = fields.Date('Début', required=True)
    date_end = fields.Date('Fin', required=True)
    is_current = fields.Boolean('Année en cours')

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        today = fields.Date.context_today(self)
        for year in self:
            if year.date_start <= today:
                raise ValidationError(
                "La date de début doit être postérieure à aujourd'hui."
                )

            if year.date_end <= today:
                raise ValidationError(
                    "La date de fin doit être postérieure à aujourd'hui."
                )
            if year.date_end <= year.date_start:
                raise ValidationError(
                    "La date de fin doit être après la date de début."
                )
    @api.constrains('is_current')
    def _check_single_current(self):
        if self.search_count([('is_current', '=', True)]) > 1:
            raise ValidationError("Une seule année peut être « en cours ».")
