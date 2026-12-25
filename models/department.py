from odoo import fields, models

class SchoolDepartment(models.Model):
    _name = 'school.department'
    _description = 'Département'
    _order = 'name'
    _code_uniq = models.Constraint('UNIQUE(code)', 'Ce code de département existe déjà.')
    
    name = fields.Char('Nom', required=True)
    code = fields.Char('Code', required=True)
    program_ids = fields.One2many('school.program', 'department_id', 'Filières')

   
