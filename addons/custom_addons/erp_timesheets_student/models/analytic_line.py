# custom_addons/erp_timesheets_student/models/analytic_line.py
from odoo import api, fields, models
from odoo.exceptions import ValidationError

class AccountAnalyticLine(models.Model):
    _inherit = 'account.analytic.line'

    # Ví dụ thêm trạng thái duyệt custom
    student_review_state = fields.Selection([
        ('draft', 'Nháp'),
        ('submitted', 'Chờ duyệt'),
        ('approved', 'Đã duyệt'),
        ('rejected', 'Từ chối'),
    ], string='Trạng thái duyệt', default='draft', tracking=True)

    # Ví dụ chặn nhập giờ âm
    @api.constrains('unit_amount')
    def _check_positive_hours(self):
        for rec in self:
            if rec.unit_amount < 0:
                raise ValidationError("Không được nhập số giờ âm!")