from math import ceil

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


TRACKED_VERSION_FIELDS = {
    "name",
    "date",
    "unit_amount",
    "project_id",
    "task_id",
    "employee_id",
    "user_id",
    "ts_start_datetime",
    "ts_end_datetime",
    "ts_billable",
    "ts_review_state",
    "ts_review_note",
    "ts_period_locked",
}


class AccountAnalyticLine(models.Model):
    _inherit = "account.analytic.line"

    ts_start_datetime = fields.Datetime(
        string="Bắt đầu",
        copy=False,
    )
    ts_end_datetime = fields.Datetime(
        string="Kết thúc",
        copy=False,
    )
    ts_billable = fields.Boolean(
        string="Tính phí",
        default=True,
    )
    ts_review_state = fields.Selection(
        [
            ("draft", "Nháp"),
            ("submitted", "Chờ duyệt"),
            ("approved", "Đã duyệt"),
            ("rejected", "Từ chối"),
        ],
        string="Trạng thái duyệt",
        default="draft",
        readonly=True,
        copy=False,
    )
    ts_review_note = fields.Char(
        string="Lý do / Ghi chú duyệt",
        copy=False,
    )
    ts_version = fields.Integer(
        string="Phiên bản",
        default=1,
        readonly=True,
        copy=False,
    )
    ts_period_locked = fields.Boolean(
        string="Kỳ đã khóa",
        default=False,
        copy=False,
    )
    ts_timer_session_id = fields.Many2one(
        "erp.timesheet.timer.session",
        string="Phiên Timer",
        readonly=True,
        copy=False,
        index=True,
    )
    ts_adjustment_ids = fields.One2many(
        "erp.timesheet.adjustment",
        "timesheet_id",
        string="Yêu cầu điều chỉnh",
        readonly=True,
    )
    ts_adjusted_delta = fields.Float(
        string="Chênh lệch điều chỉnh",
        compute="_compute_ts_adjustment_summary",
    )
    ts_effective_hours = fields.Float(
        string="Giờ hiệu lực sau điều chỉnh",
        compute="_compute_ts_adjustment_summary",
    )

    @api.depends("unit_amount", "ts_adjustment_ids.state", "ts_adjustment_ids.delta_hours")
    def _compute_ts_adjustment_summary(self):
        for line in self:
            approved_adjs = line.ts_adjustment_ids.filtered(lambda a: a.state == "approved")
            delta = sum(approved_adjs.mapped("delta_hours"))
            line.ts_adjusted_delta = round(delta, 4)
            line.ts_effective_hours = round((line.unit_amount or 0.0) + delta, 4)

    @staticmethod
    def _ts_interval_hours(start, end, is_timer):
        seconds = (end - start).total_seconds()
        if is_timer:
            # G0: round each timer segment up to a whole minute.
            return round(ceil(seconds / 60.0) / 60.0, 4)
        return seconds / 3600.0

    @api.onchange("ts_start_datetime", "ts_end_datetime")
    def _onchange_ts_datetimes(self):
        for line in self:
            if line.ts_start_datetime and line.ts_end_datetime and line.ts_end_datetime > line.ts_start_datetime:
                line.unit_amount = self._ts_interval_hours(
                    line.ts_start_datetime, line.ts_end_datetime, line.ts_timer_session_id
                )

    def _is_timesheet_admin(self):
        return self.env.is_superuser() or self.env.user.has_group("hr_timesheet.group_timesheet_manager")

    def _check_can_write(self, values):
        if (
            self.env.user.has_group("erp_timesheets_student.group_ts_pm")
            and all(line.project_id and line.project_id.user_id == self.env.user for line in self)
            and set(values.keys()) <= {"ts_review_state", "ts_review_note", "ts_version"}
        ):
            return
        return super()._check_can_write(values)

    def _validate_task_project_access(self, project, task, owner_user):
        if not project:
            return
        if not project.allow_timesheets:
            raise ValidationError(_("Dự án này không cho phép ghi nhận giờ công!"))
        if task:
            if task.project_id and task.project_id != project:
                raise ValidationError(_("Công việc không thuộc dự án đã chọn!"))
            if not self._is_timesheet_admin() and project.user_id != self.env.user:
                check_user = owner_user or self.env.user
                if task.user_ids and check_user not in task.user_ids:
                    raise AccessError(_("Nhân viên không được phân công vào công việc này!"))
                if (
                    project.privacy_visibility == "followers"
                    and check_user.partner_id not in project.message_partner_ids
                    and project.user_id != check_user
                ):
                    raise AccessError(_("Nhân viên không có quyền truy cập dự án riêng tư này!"))

    def _get_line_owner_user(self, line):
        return line.employee_id.user_id or line.user_id

    @api.constrains("unit_amount", "ts_start_datetime", "ts_end_datetime", "project_id")
    def _check_positive_hours_and_datetimes(self):
        for line in self:
            if not line.project_id:
                continue
            if line.unit_amount < 0.01:
                raise ValidationError(_("Thời lượng tối thiểu là 0.01 giờ!"))
            if bool(line.ts_start_datetime) != bool(line.ts_end_datetime):
                raise ValidationError(_("Phải nhập đầy đủ cả thời điểm bắt đầu và kết thúc!"))
            if line.ts_start_datetime and line.ts_end_datetime and line.ts_end_datetime <= line.ts_start_datetime:
                raise ValidationError(_("Thời điểm kết thúc phải sau thời điểm bắt đầu!"))

    @api.constrains("project_id", "task_id", "employee_id", "user_id")
    def _check_task_and_project_permission(self):
        for line in self:
            if not line.project_id:
                continue
            owner_user = self._get_line_owner_user(line) or self.env.user
            self._validate_task_project_access(line.project_id, line.task_id, owner_user)

    @api.constrains("employee_id", "user_id", "ts_start_datetime", "ts_end_datetime", "project_id", "ts_review_state")
    def _check_time_overlap(self):
        for line in self:
            if (
                not line.project_id
                or not line.ts_start_datetime
                or not line.ts_end_datetime
                or line.ts_review_state == "rejected"
            ):
                continue

            if line.employee_id:
                self.env.cr.execute(
                    "SELECT id FROM hr_employee WHERE id = %s FOR UPDATE",
                    [line.employee_id.id],
                )
                owner_domain = [("employee_id", "=", line.employee_id.id)]
            elif line.user_id:
                owner_domain = [("user_id", "=", line.user_id.id)]
            else:
                continue

            domain = owner_domain + [
                ("id", "!=", line.id),
                ("project_id", "!=", False),
                ("ts_start_datetime", "!=", False),
                ("ts_end_datetime", "!=", False),
                ("ts_review_state", "!=", "rejected"),
                ("ts_start_datetime", "<", line.ts_end_datetime),
                ("ts_end_datetime", ">", line.ts_start_datetime),
            ]
            conflict = self.env["account.analytic.line"].sudo().search(domain, limit=1)
            if conflict:
                raise ValidationError(
                    _(
                        "Khoảng thời gian bị chồng lấn với dòng giờ công '%(name)s' (%(start)s - %(end)s).",
                        name=conflict.name or "-",
                        start=conflict.ts_start_datetime,
                        end=conflict.ts_end_datetime,
                    )
                )

    @api.model_create_multi
    def create(self, vals_list):
        is_admin = self._is_timesheet_admin()
        for vals in vals_list:
            if not vals.get("project_id"):
                continue
            if vals.get("ts_period_locked"):
                raise ValidationError(_("Không thể tạo dòng giờ công trong kỳ đã khóa!"))
            if not is_admin:
                emp_id = vals.get("employee_id")
                owner_user = self.env.user
                if emp_id:
                    emp = self.env["hr.employee"].browse(emp_id)
                    if emp.user_id and emp.user_id != self.env.user:
                        raise AccessError(_("Bạn chỉ được phép ghi giờ công cho chính mình!"))
                    owner_user = emp.user_id or self.env.user
                if vals.get("user_id") and vals.get("user_id") != self.env.user.id:
                    raise AccessError(_("Bạn chỉ được phép ghi giờ công cho chính mình!"))
                project = self.env["project.project"].browse(vals["project_id"])
                task = self.env["project.task"].browse(vals["task_id"]) if vals.get("task_id") else self.env["project.task"]
                self._validate_task_project_access(project, task, owner_user)

            start_dt = fields.Datetime.to_datetime(vals.get("ts_start_datetime"))
            end_dt = fields.Datetime.to_datetime(vals.get("ts_end_datetime"))
            if start_dt and end_dt and end_dt > start_dt:
                vals["unit_amount"] = self._ts_interval_hours(
                    start_dt, end_dt, vals.get("ts_timer_session_id")
                )

            vals["ts_review_state"] = "draft"
            vals["ts_version"] = 1
        return super().create(vals_list)

    def write(self, vals):
        vals = dict(vals)
        expected_version = vals.pop("expected_ts_version", None)
        return self._ts_write_checked(vals, expected_version)

    def _ts_write_checked(self, vals, expected_version=None, *, allow_transition=False):
        # Only validated review actions can request a transition, never client context.
        if expected_version is None:
            expected_version = self.env.context.get("expected_ts_version")

        is_admin = self._is_timesheet_admin()

        if expected_version is not None and self:
            # A previous action in this transaction may still have a pending ORM write.
            self.flush_recordset(["ts_version"])
            self.env.cr.execute(
                "SELECT id, ts_version FROM account_analytic_line WHERE id IN %s FOR UPDATE",
                [tuple(self.ids)],
            )
            db_versions = dict(self.env.cr.fetchall())
            for rec in self:
                current_version = db_versions.get(rec.id)
                if current_version != expected_version:
                    raise ValidationError(
                        _(
                            "Xung đột phiên bản: hồ sơ đã được cập nhật lên v%(cur)s (kỳ vọng v%(exp)s). Vui lòng tải lại!",
                            cur=current_version,
                            exp=expected_version,
                        )
                    )

        timesheet_recs = self.filtered(lambda r: r.project_id)
        system_invoice_link = bool(vals) and set(vals.keys()) <= {"timesheet_invoice_id"}
        if timesheet_recs:
            if not allow_transition and ("ts_review_state" in vals or "ts_version" in vals):
                raise AccessError(_("Không được sửa trực tiếp trạng thái duyệt hoặc phiên bản!"))

            for rec in timesheet_recs:
                if not is_admin and not allow_transition and not system_invoice_link:
                    owner_user = self._get_line_owner_user(rec)
                    if owner_user and owner_user != self.env.user:
                        raise AccessError(_("Bạn không có quyền sửa dòng giờ công của nhân viên khác!"))
                if rec.ts_period_locked:
                    raise ValidationError(_("Kỳ giờ công đã khóa, không thể chỉnh sửa!"))
                if rec.ts_review_state == "submitted" and not allow_transition:
                    raise ValidationError(_("Không thể sửa dòng giờ công đang chờ duyệt."))
                if rec.ts_review_state == "approved" and not system_invoice_link:
                    raise ValidationError(_("Dòng giờ công đã duyệt, không thể chỉnh sửa trực tiếp!"))

        bump_version = bool(TRACKED_VERSION_FIELDS.intersection(vals.keys())) and not self.env.context.get("ts_skip_version_bump")

        if {"ts_start_datetime", "ts_end_datetime", "unit_amount", "ts_timer_session_id"}.intersection(vals) and timesheet_recs:
            for rec in self:
                start_dt = (
                    fields.Datetime.to_datetime(vals["ts_start_datetime"])
                    if "ts_start_datetime" in vals
                    else rec.ts_start_datetime
                )
                end_dt = (
                    fields.Datetime.to_datetime(vals["ts_end_datetime"])
                    if "ts_end_datetime" in vals
                    else rec.ts_end_datetime
                )
                rec_vals = dict(vals)
                if rec.project_id and start_dt and end_dt and end_dt > start_dt:
                    rec_vals["unit_amount"] = self._ts_interval_hours(
                        start_dt, end_dt, vals.get("ts_timer_session_id", rec.ts_timer_session_id)
                    )
                if bump_version and rec.project_id:
                    rec_vals["ts_version"] = rec.ts_version + 1
                super(AccountAnalyticLine, rec).write(rec_vals)
            return True

        if bump_version and timesheet_recs:
            non_ts = self - timesheet_recs
            if non_ts:
                super(AccountAnalyticLine, non_ts).write(vals)
            for rec in timesheet_recs:
                rec_vals = dict(vals)
                rec_vals["ts_version"] = rec.ts_version + 1
                super(AccountAnalyticLine, rec).write(rec_vals)
            return True

        return super().write(vals)

    def unlink(self):
        for rec in self.filtered(lambda r: r.project_id):
            if rec.ts_period_locked:
                raise ValidationError(_("Kỳ giờ công đã khóa, không thể xóa!"))
            if rec.ts_review_state == "submitted":
                raise ValidationError(_("Không thể xóa dòng giờ công đang chờ duyệt."))
            if rec.ts_review_state == "approved":
                raise ValidationError(_("Dòng giờ công đã duyệt, không thể xóa!"))
        return super().unlink()

    def action_submit(self, expected_version=None):
        for rec in self:
            if not rec.project_id:
                continue
            owner_user = self._get_line_owner_user(rec)
            if not self._is_timesheet_admin() and owner_user != self.env.user:
                raise AccessError(_("Chỉ chủ sở hữu dòng giờ công mới được gửi duyệt!"))
            if rec.ts_period_locked:
                raise ValidationError(_("Kỳ giờ công đã khóa, không thể gửi duyệt!"))
            if rec.ts_review_state not in ("draft", "rejected"):
                raise ValidationError(_("Chỉ có thể gửi duyệt dòng đang ở trạng thái Nháp hoặc Từ chối!"))
            rec._ts_write_checked({"ts_review_state": "submitted"}, expected_version, allow_transition=True)
        return True

    def action_approve(self, expected_version=None):
        if not self.env.user.has_group("erp_timesheets_student.group_ts_pm") and not self._is_timesheet_admin():
            raise AccessError(_("Chỉ Quản lý dự án mới có quyền duyệt giờ công!"))
        for rec in self:
            if not rec.project_id:
                continue
            if not self._is_timesheet_admin() and rec.project_id.user_id != self.env.user:
                raise AccessError(_("Quản lý chỉ được duyệt giờ thuộc dự án mình phụ trách!"))
            if rec.ts_period_locked:
                raise ValidationError(_("Kỳ giờ công đã khóa!"))
            if rec.ts_review_state != "submitted":
                raise ValidationError(_("Chỉ có thể duyệt dòng đang ở trạng thái Chờ duyệt!"))
            rec._ts_write_checked({"ts_review_state": "approved"}, expected_version, allow_transition=True)
        return True

    def action_reject(self, reason="", expected_version=None):
        if not self.env.user.has_group("erp_timesheets_student.group_ts_pm") and not self._is_timesheet_admin():
            raise AccessError(_("Chỉ Quản lý dự án mới có quyền từ chối giờ công!"))
        if not (reason or "").strip():
            raise ValidationError(_("Phải nhập lý do khi từ chối giờ công!"))
        for rec in self:
            if not rec.project_id:
                continue
            if not self._is_timesheet_admin() and rec.project_id.user_id != self.env.user:
                raise AccessError(_("Quản lý chỉ được từ chối giờ thuộc dự án mình phụ trách!"))
            if rec.ts_period_locked:
                raise ValidationError(_("Kỳ giờ công đã khóa!"))
            if rec.ts_review_state != "submitted":
                raise ValidationError(_("Chỉ có thể từ chối dòng đang ở trạng thái Chờ duyệt!"))
            rec._ts_write_checked({
                "ts_review_state": "rejected",
                "ts_review_note": reason.strip(),
            }, expected_version, allow_transition=True)
        return True
