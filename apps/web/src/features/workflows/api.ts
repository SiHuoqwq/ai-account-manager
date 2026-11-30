export type Choice = { id: number; label: string };
export type Person = { id: number; name: string | null; email: string; role: string; is_active: boolean; job_title: string | null };
export type Account = { id: number; name: string; identifier: string; tool_id: number; status: string };
export type Device = { id: number; name: string; user_id: number; status: string };
export type Tool = { id: number; name: string; is_active: boolean };
export type Template = { job_title: string; tool_ids: number[] };
export type Subscription = { id: number; account_id: number; plan_name: string; status: string };
export type Task = {
  id: number; task_type: string; action: string | null; status: string; user_id: number | null;
  account_id: number | null; assignee_user_id: number | null; due_date: string | null; priority: string;
  processing_notes: string | null; recipient_user_id: number | null; completed_by_user_id: number | null;
  completed_at: string | null; resolution: string | null; external_reference: string | null;
  snapshot: { account_name?: string; identifier?: string; tool_id?: number; tool_name?: string; device_name?: string;
    plan_name?: string; amount?: string; currency?: string; next_renewal_date?: string } | null;
};
export type Ticket = { id: number; request_type: string; description: string; status: string;
  processing_notes: string | null; account_id: number | null; submitted_by_user_id: number; processed_by_user_id: number | null };
export const labels: Record<string, string> = {
  onboarding: "入职", onboard: "开通与分配", confirm: "员工确认", offboarding: "离职", revoke: "回收访问权限",
  logout: "设备退出", handover: "账号交接", password_change: "外部改密", billing_review: "离职订阅处置",
  renewal: "续费处理", deactivation: "停用账号", deactivation_check: "停用检查", pending: "待处理",
  in_progress: "处理中", completed: "已完成", archived: "已归档", submitted: "已提交", rejected: "已驳回",
  cancelled: "已撤销", problem: "账号问题", change: "变更申请", low: "低", medium: "普通", high: "高", urgent: "紧急",
  assign: "分配现有账号", provision: "开通新账号", skip: "跳过", transfer: "继续使用并移交", cancel: "已停续费",
  verify: "待核实", renew: "已续费"
};
export type Payload = Record<string, unknown>;
export type Mutate = (path: string, method: string, data: Payload) => Promise<boolean>;
export async function api<T>(path: string, method = "GET", data?: Payload): Promise<T> {
  const response = await fetch("/api/" + path, { credentials: "include", method,
    headers: data ? { "Content-Type": "application/json" } : undefined, body: data ? JSON.stringify(data) : undefined });
  if (!response.ok) {
    const result = await response.json().catch(() => ({}));
    throw new Error(typeof result.detail === "string" && /[\u3400-\u9fff]/.test(result.detail)
      ? result.detail : "操作失败，请检查填写内容及登录状态");
  }
  return response.json();
}
