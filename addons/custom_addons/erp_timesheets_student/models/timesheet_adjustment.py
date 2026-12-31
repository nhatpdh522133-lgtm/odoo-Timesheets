from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


TRACKED_ADJUSTMENT_FIELDS = {
    "name",
    "timesheet_id",
    "adjusted_hours",
    "reason",
    "decision_note",
    "invoice_ref",
    "state",
}


class ErpTimesheetAdjustment(models.Model):
    _name = "erp.timesheet.adjustment"
    _description = "Timesheet Adjustment Request"
    _order = "id desc"

    name = fields.Char(
        string="Tiêu đề điều chỉnh",
        required=True,
        default=lambda self: _("Yêu cầu điều chỉnh giờ công"),
    )
    company_id = fields.Many2one(
        "res.company",
        string="Công ty",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    timesheet_id = fields.Many2one(
        "account.analytic.line",
        string="Dòng giờ công gốc",
        required=True,
        ondelete="restrict",
        index=True,
    )
    employee_id = fields.Many2one(
        "hr.employee",
        string="Nhân viên",
        related="timesheet_id.employee_id",
        store=True,
        readonly=True,
    )
    project_id = fields.Many2one(
        "project.project",
        string="Dự án",
        related="timesheet_id.project_id",
        store=True,
        readonly=True,
    )
    task_id = fields.Many2one(
        "project.task",
        string="Công việc",
        related="timesheet_id.task_id",
        store=True,
        readonly=True,
    )
    requested_by_id = fields.Many2one(
        "res.users",
        string="Người yêu cầu",
        required=True,
        default=lambda self: self.env.user,
        readonly=True,
        copy=False,
    )
    approved_by_id = fields.Many2one(
        "res.users",
        string="Người xử lý",
        readonly=True,
        copy=False,
    )
    acted_at = fields.Datetime(
        string="Thời điểm xử lý",
        readonly=True,
        copy=False,
    )

    original_hours = fields.Float(
        string="Giờ gốc",
        required=True,
        readonly=True,
        copy=False,
    )
    adjusted_hours = fields.Float(
        string="Giờ sau điều chỉnh",
        required=True,
    )
    delta_hours = fields.Float(
        string="Chênh lệch (giờ)",
        compute="_compute_delta_hours",
        store=True,
    )
    reason = fields.Text(
        string="Lý do điều chỉnh",
        required=True,
    )
    decision_note = fields.Char(
        string="Ghi chú duyệt / từ chối",
        copy=False,
    )

    invoice_ref = fields.Char(
        string="Tham chiếu hóa đơn",
        copy=False,
    )
    invoice_record_id = fields.Integer(
        string="ID hóa đơn tham chiếu",
        readonly=True,
        copy=False,
    )
    has_invoice_ref = fields.Boolean(
        string="Có tham chiếu hóa đơn",
        compute="_compute_has_invoice_ref",
        store=True,
    )

    target_timesheet_version = fields.Integer(
        string="Phiên bản dòng gốc",
        readonly=True,
        copy=False,
    )
    version = fields.Integer(
        string="Phiên bản phiếu",
        default=1,
        readonly=True,
        copy=False,
    )
    state = fields.Selection(
        [
            ("draft", "Nháp"),
            ("submitted", "Chờ duyệt"),
            ("approved", "Đã duyệt"),
            ("rejected", "Từ chối"),
            ("cancelled", "Đã hủy"),
        ],
        string="Trạng thái",
        default="draft",
        required=True,
        readonly=True,
        copy=False,
        index=True,
    )

    @api.depends("original_hours", "adjusted_hours")
    def _compute_delta_hours(self):
        for rec in self:
            rec.delta_hours = round((rec.adjusted_hours or 0.0) - (rec.original_hours or 0.0), 4)

    @api.depends("invoice_ref", "invoice_record_id")
    def _compute_has_invoice_ref(self):
        for rec in self:
            rec.has_invoice_ref = bool((rec.invoice_ref or "").strip() or rec.invoice_record_id)

    def _is_timesheet_admin(self):
        return self.env.is_superuser() or self.env.user.has_group("hr_timesheet.group_timesheet_manager")

    @staticmethod
    def _get_timesheet_invoice_snapshot(line):
        if "timesheet_invoice_id" in line._fields and line.timesheet_invoice_id:
            inv = line.timesheet_invoice_id
            return inv.name or str(inv.id), inv.id
        return "", 0

    @api.model
    def _validate_source_timesheet(self, line, check_owner=True):
        if not line or not line.exists() or not line.project_id:
            raise ValidationError(_("Phải chọn dòng giờ công dự án hợp lệ!"))

        is_invoiced = bool("timesheet_invoice_id" in line._fields and line.timesheet_invoice_id)
        if line.ts_review_state != "approved" and not line.ts_period_locked and not is_invoiced:
            raise ValidationError(
                _("Chỉ tạo yêu cầu điều chỉnh cho dòng giờ công đã duyệt, đã khóa kỳ hoặc đã gắn hóa đơn!")
            )

        if check_owner and not self._is_timesheet_admin():
            owner_user = line.employee_id.user_id or line.user_id
            if owner_user and owner_user != self.env.user:
                raise AccessError(_("Bạn chỉ được tạo yêu cầu điều chỉnh cho dòng giờ công của chính mình!"))

    @api.constrains("adjusted_hours", "original_hours", "reason", "timesheet_id")
    def _check_adjustment_values(self):
        for rec in self:
            if not (rec.reason or "").strip():
                raise ValidationError(_("Phải nhập lý do điều chỉnh giờ công!"))
            if rec.adjusted_hours < 0.0:
                raise ValidationError(_("Số giờ sau điều chỉnh không được âm!"))
            if abs((rec.adjusted_hours or 0.0) - (rec.original_hours or 0.0)) < 0.0001:
                raise ValidationError(_("Số giờ điều chỉnh phải khác với số giờ gốc!"))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            line_id = vals.get("timesheet_id")
            if not line_id:
                raise ValidationError(_("Phải chọn dòng giờ công gốc!"))
            line = self.env["account.analytic.line"].browse(line_id)
            self._validate_source_timesheet(line, check_owner=True)

            inv_name, inv_id = self._get_timesheet_invoice_snapshot(line)
            if inv_name and not vals.get("invoice_ref"):
                vals["invoice_ref"] = inv_name
            if inv_id:
                vals["invoice_record_id"] = inv_id

            vals["company_id"] = line.company_id.id or self.env.company.id
            vals["requested_by_id"] = self.env.user.id
            vals["original_hours"] = line.unit_amount
            vals["target_timesheet_version"] = line.ts_version
            vals["state"] = "draft"
            vals["version"] = 1
        return super().create(vals_list)

    def write(self, vals):
        vals = dict(vals)
        expected_version = vals.pop("expected_version", None)
        return self._adj_write_checked(vals, expected_version)

    def _adj_write_checked(self, vals, expected_version=None, *, allow_transition=False):
        if expected_version is None:
            expected_version = self.env.context.get("expected_version")

        if expected_version is not None and self:
            self.flush_recordset(["version"])
            self.env.cr.execute(
                "SELECT id, version FROM erp_timesheet_adjustment WHERE id IN %s FOR UPDATE",
                [tuple(self.ids)],
            )
            db_versions = dict(self.env.cr.fetchall())
            for rec in self:
                current_version = db_versions.get(rec.id)
                if current_version != expected_version:
                    raise ValidationError(
                        _(
                            "Xung đột phiên bản phiếu điều chỉnh: đang ở v%(cur)s (kỳ vọng v%(exp)s). Vui lòng tải lại!",
                            cur=current_version,
                            exp=expected_version,
                        )
                    )

        if not allow_transition and (
            "state" in vals or "version" in vals or "original_hours" in vals
        ):
            raise AccessError(_("Không được sửa trực tiếp trạng thái, giờ gốc hoặc phiên bản phiếu!"))

        is_admin = self._is_timesheet_admin()
        for rec in self:
            if rec.state == "approved":
                raise ValidationError(_("Phiếu điều chỉnh đã duyệt, không thể chỉnh sửa!"))
            if rec.state == "cancelled" and not allow_transition:
                raise ValidationError(_("Phiếu điều chỉnh đã hủy, không thể chỉnh sửa!"))
            if rec.state == "submitted" and not allow_transition:
                raise ValidationError(_("Không thể sửa phiếu điều chỉnh đang chờ duyệt!"))
            if not is_admin and not allow_transition and rec.requested_by_id != self.env.user:
                raise AccessError(_("Chỉ người tạo phiếu mới có quyền chỉnh sửa!"))

        bump_version = bool(TRACKED_ADJUSTMENT_FIELDS.intersection(vals.keys()))
        if bump_version:
            for rec in self:
                rec_vals = dict(vals)
                rec_vals["version"] = rec.version + 1
                super(ErpTimesheetAdjustment, rec).write(rec_vals)
            return True
        return super().write(vals)

    def unlink(self):
        for rec in self:
            if rec.state in ("submitted", "approved"):
                raise ValidationError(_("Không thể xóa phiếu điều chỉnh đang chờ duyệt hoặc đã duyệt!"))
        return super().unlink()

    def action_submit(self, expected_version=None):
        is_admin = self._is_timesheet_admin()
        for rec in self:
            if not is_admin and rec.requested_by_id != self.env.user:
                raise AccessError(_("Chỉ người yêu cầu mới được gửi duyệt phiếu điều chỉnh!"))
            if rec.state not in ("draft", "rejected"):
                raise ValidationError(_("Chỉ được gửi duyệt phiếu ở trạng thái Nháp hoặc Từ chối!"))

            self.env.cr.execute(
                "SELECT id FROM account_analytic_line WHERE id = %s FOR UPDATE",
                [rec.timesheet_id.id],
            )
            pending = self.sudo().search([
                ("id", "!=", rec.id),
                ("timesheet_id", "=", rec.timesheet_id.id),
                ("state", "=", "submitted"),
            ], limit=1)
            if pending:
                raise ValidationError(_("Dòng giờ công này đã có một yêu cầu điều chỉnh khác đang chờ duyệt!"))

            rec._adj_write_checked({"state": "submitted"}, expected_version, allow_transition=True)
        return True

    def action_approve(self, expected_version=None, note=""):
        if not self.env.user.has_group("erp_timesheets_student.group_ts_pm") and not self._is_timesheet_admin():
            raise AccessError(_("Chỉ Quản lý dự án mới có quyền duyệt yêu cầu điều chỉnh!"))
        for rec in self:
            if not self._is_timesheet_admin() and rec.project_id.user_id != self.env.user:
                raise AccessError(_("Quản lý chỉ được duyệt điều chỉnh thuộc dự án mình phụ trách!"))
            if rec.state != "submitted":
                raise ValidationError(_("Chỉ được duyệt phiếu đang ở trạng thái Chờ duyệt!"))
            vals = {
                "state": "approved",
                "approved_by_id": self.env.user.id,
                "acted_at": fields.Datetime.now(),
            }
            if (note or "").strip():
                vals["decision_note"] = note.strip()
            rec._adj_write_checked(vals, expected_version, allow_transition=True)
        return True

    def action_reject(self, reason="", expected_version=None):
        if not self.env.user.has_group("erp_timesheets_student.group_ts_pm") and not self._is_timesheet_admin():
            raise AccessError(_("Chỉ Quản lý dự án mới có quyền từ chối yêu cầu điều chỉnh!"))
        for rec in self:
            if not self._is_timesheet_admin() and rec.project_id.user_id != self.env.user:
                raise AccessError(_("Quản lý chỉ được từ chối điều chỉnh thuộc dự án mình phụ trách!"))
            if rec.state != "submitted":
                raise ValidationError(_("Chỉ được từ chối phiếu đang ở trạng thái Chờ duyệt!"))
            final_reason = (reason or rec.decision_note or "").strip()
            if not final_reason:
                raise ValidationError(_("Phải nhập lý do khi từ chối yêu cầu điều chỉnh!"))
            rec._adj_write_checked({
                "state": "rejected",
                "approved_by_id": self.env.user.id,
                "acted_at": fields.Datetime.now(),
                "decision_note": final_reason,
            }, expected_version, allow_transition=True)
        return True

    def action_cancel(self):
        is_admin = self._is_timesheet_admin()
        for rec in self:
            if not is_admin and rec.requested_by_id != self.env.user:
                raise AccessError(_("Chỉ người yêu cầu mới được hủy phiếu điều chỉnh!"))
            if rec.state not in ("draft", "submitted"):
                raise ValidationError(_("Chỉ có thể hủy phiếu ở trạng thái Nháp hoặc Chờ duyệt!"))
            rec._adj_write_checked({"state": "cancelled"}, allow_transition=True)
        return True
