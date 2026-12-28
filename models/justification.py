from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

ADMIN = 'school_management.group_school_admin'
SECRETARY = 'school_management.group_school_secretary'
# Champs que seul le workflow peut écrire
PROTECTED = {'state', 'decided_by', 'decision_date'}

class SchoolJustification(models.Model):
    _name = 'school.justification'
    _description = "Justification d'absence"
    _inherit = ['mail.thread']
    _order = 'create_date desc'

    attendance_id = fields.Many2one('school.attendance', 'Absence', required=True, ondelete='restrict',
                                    domain="[('status', '=', 'absent'), ('justification_state', 'in', ['none', 'refused'])]")
    student_id = fields.Many2one(related='attendance_id.student_id', store=True)
    module_id = fields.Many2one(related='attendance_id.module_id', store=True)
    reason = fields.Text('Motif', required=True)
    document = fields.Binary('Document justificatif', attachment=True,
                             groups='school_management.group_school_admin,'
                                    'school_management.group_school_secretary,'
                                    'school_management.group_school_student')
    document_name = fields.Char('Nom du fichier')
    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('submitted', 'Soumise'),
        ('accepted', 'Acceptée'),
        ('refused', 'Refusée'),
    ], 'Statut', default='draft', required=True, tracking=True, copy=False)
    decision_note = fields.Text('Commentaire de décision', tracking=True)
    decided_by = fields.Many2one('res.users', 'Décidé par', readonly=True, copy=False)
    decision_date = fields.Datetime('Date de décision', readonly=True, copy=False)

    @api.depends('student_id.name', 'module_id.name')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s - %s' % (rec.student_id.name, rec.module_id.name)

    @api.constrains('attendance_id', 'state')
    def _check_attendance(self):
        for rec in self:
            if rec.attendance_id.sudo().status != 'absent':
                raise ValidationError("On ne peut justifier qu'une absence.")
            if rec.state != 'refused' and self.sudo().search_count([
                    ('attendance_id', '=', rec.attendance_id.id),
                    ('id', '!=', rec.id), ('state', '!=', 'refused')]):
                raise ValidationError("Une justification existe déjà pour cette absence.")

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        # Contrôle après création : couvre aussi les valeurs « default_* » du contexte
        if not self.env.su and any(r.state != 'draft' or r.decided_by for r in records):
            raise AccessError("Une justification doit être créée en brouillon.")
        return records

    def write(self, vals):
        if not self.env.su:
            if PROTECTED & set(vals):
                raise AccessError("Utilisez les boutons du workflow.")
            if {'attendance_id', 'reason', 'document'} & set(vals) and any(r.state != 'draft' for r in self):
                raise UserError("Une justification soumise n'est plus modifiable.")
        return super().write(vals)

    def action_submit(self):
        self.check_access('write')
        for rec in self:
            if rec.state != 'draft':
                raise UserError("Déjà soumise.")
            if not rec.sudo().document:
                raise UserError("Joignez un document justificatif.")
        self.sudo().write({'state': 'submitted'})

    def _decide(self, state):
        user = self.env.user
        if not (user.has_group(SECRETARY) or user.has_group(ADMIN)):
            raise AccessError("Seul le secrétaire général décide.")
        self.check_access('read')
        if any(rec.state != 'submitted' for rec in self):
            raise UserError("Seule une justification soumise peut être traitée.")
        self.sudo().write({'state': state, 'decided_by': user.id,
                           'decision_date': fields.Datetime.now()})
        label = 'acceptée' if state == 'accepted' else 'refusée'
        for rec in self:
            self.env['school.notification']._notify(
                rec.student_id.sudo().user_id, 'Justification %s' % label,
                rec.sudo().attendance_id.display_name, 'justification')

    def action_accept(self):
        self._decide('accepted')

    def action_refuse(self):
        if any(not rec.decision_note for rec in self):
            raise UserError("Indiquez le motif du refus dans le commentaire.")
        self._decide('refused')