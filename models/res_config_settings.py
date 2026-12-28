from odoo import fields, models
class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    school_absence_threshold = fields.Integer(
        "Seuil d'absences par module", default=3,
        config_parameter='school_management.absence_threshold')
