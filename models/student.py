from odoo import fields, models

class SchoolStudent(models.Model):
    _name = 'school.student'
    _description = 'Étudiant'

    name = fields.Char(string='Nom complet', required=True)
    class_id = fields.Many2one('school.class',string='Classe')