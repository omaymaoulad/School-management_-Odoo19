from odoo import fields, models

class SchoolLevel(models.Model):
    _name = 'school.level'
    _description = "Niveau d'études"
    _order = 'sequence, name'

    name = fields.Char('Nom', required=True)
    sequence = fields.Integer('Ordre', default=10)
