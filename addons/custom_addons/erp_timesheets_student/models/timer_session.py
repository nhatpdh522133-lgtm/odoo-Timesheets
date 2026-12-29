import uuid
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


class ErpTimesheetTimerSession(models.Model):
    _name = "erp.timesheet.timer.session"
    _description = "Timesheet Start/Stop Timer Session"
    _order = "id desc"

    name = fields.Char(string="Nội dung", required=True, default=lambda self: _("Phiên làm việc"))
    user_id = fields.Many2one(
        "res.users",
        string="Người dùng",
        required=True,
        default=lambda self: self.env.user,
        index=True,
    )
    employee_id = fields.Many2one(
        "hr.employee",
        string="Nhân viên",
        compute="_compute_employee_id",
        store=True,
        readonly=False,
        index=True,
    )
    project_id = fields.Many2one("project.project", string="Dự án", required=True, index=True)
    task_id = fields.Many2one("project.task", string="Công việc", index=True)
    ts_billable = fields.Boolean(string="Tính phí", default=True)

    start_datetime = fields.Datetime(string="Bắt đầu", required=True, default=fields.Datetime.now)
    stop_datetime = fields.Datetime(string="Kết thúc", readonly=True, copy=False)
    state = fields.Selection(
        [("running", "Đang chạy"), ("stopped", "Đã dừng"), ("cancelled", "Đã hủy")],
        string="Trạng thái",
        default="running",
        required=True,
        index=True,
    )

    stop_token = fields.Char(string="Stop Token", copy=False, index=True)
    timesheet_id = fields.Many2one(
        "account.analytic.line",
        string="Dòng giờ công",
        readonly=True,
        copy=False,
    )

    def init(self):
        super().init()
        self.env.cr.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS erp_ts_timer_one_running_per_user
            ON erp_timesheet_timer_session (user_id)
            WHERE state = 'running'
            """
        )
        self.env.cr.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS erp_ts_timer_unique_stop_token
            ON erp_timesheet_timer_session (stop_token)
            WHERE stop_token IS NOT NULL
            """
        )

    @api.depends("user_id")
    def _compute_employee_id(self):
        Employee = self.env["hr.employee"].sudo()
        for rec in self:
            emp = Employee.search([("user_id", "=", rec.user_id.id)], limit=1)
            rec.employee_id = emp.id if emp else False

    @api.model
    def action_get_or_start_timer(self, project_id, task_id=False, name=False, ts_billable=True):
        user = self.env.user
        # Khóa các timer running của user hiện tại để reload / mở nhiều tab không tạo 2 phiên
        self.env.cr.execute(
            """
            SELECT id FROM erp_timesheet_timer_session
            WHERE user_id = %s AND state = 'running'
            ORDER BY id DESC
            FOR UPDATE
            """,
            (user.id,),
        )
        rows = self.env.cr.fetchall()
        if rows:
            session = self.browse(rows[0][0])
            return {
                "session_id": session.id,
                "state": session.state,
                "start_datetime": fields.Datetime.to_string(session.start_datetime),
                "timesheet_id": session.timesheet_id.id or False,
                "reused": True,
            }

        session = self.create({
            "name": (name or "").strip() or _("Phiên làm việc"),
            "user_id": user.id,
            "project_id": project_id,
            "task_id": task_id or False,
            "ts_billable": bool(ts_billable),
            "start_datetime": fields.Datetime.now(),
            "state": "running",
        })
        return {
            "session_id": session.id,
            "state": session.state,
            "start_datetime": fields.Datetime.to_string(session.start_datetime),
            "timesheet_id": False,
            "reused": False,
        }

    def action_stop_timer(self, stop_token=None):
        self.ensure_one()
        if self.user_id != self.env.user and not self.env.user.has_group("hr_timesheet.group_timesheet_manager"):
            raise AccessError(_("Bạn chỉ có thể dừng timer của chính mình!"))

        # Lock hàng timer trước để 2 tab bấm Stop đồng thời phải xếp hàng
        self.env.cr.execute(
            """
            SELECT state, timesheet_id, stop_token
            FROM erp_timesheet_timer_session
            WHERE id = %s
            FOR UPDATE
            """,
            (self.id,),
        )
        row = self.env.cr.fetchone()
        if not row:
            raise UserError(_("Không tìm thấy phiên timer."))

        current_state, existing_ts_id, existing_token = row
        if current_state == "stopped" and existing_ts_id:
            return {
                "session_id": self.id,
                "state": "stopped",
                "timesheet_id": existing_ts_id,
                "stop_token": existing_token,
                "idempotent": True,
            }
        if current_state != "running":
            raise UserError(_("Chỉ có thể dừng phiên timer đang chạy."))

        stop_dt = fields.Datetime.now()
        hours = (stop_dt - self.start_datetime).total_seconds() / 3600.0
        if hours <= 0:
            raise ValidationError(_("Thời lượng phiên timer phải lớn hơn 0!"))

        timesheet = self.env["account.analytic.line"].create({
            "name": self.name,
            "date": fields.Datetime.context_timestamp(self, self.start_datetime).date(),
            "project_id": self.project_id.id,
            "task_id": self.task_id.id if self.task_id else False,
            "employee_id": self.employee_id.id if self.employee_id else False,
            "user_id": self.user_id.id,
            "ts_start_datetime": self.start_datetime,
            "ts_end_datetime": stop_dt,
            "ts_billable": self.ts_billable,
            "unit_amount": round(hours, 4),
        })

        final_token = stop_token or str(uuid.uuid4())
        self.write({
            "state": "stopped",
            "stop_datetime": stop_dt,
            "stop_token": final_token,
            "timesheet_id": timesheet.id,
        })
        return {
            "session_id": self.id,
            "state": "stopped",
            "timesheet_id": timesheet.id,
            "stop_token": final_token,
            "idempotent": False,
        }
