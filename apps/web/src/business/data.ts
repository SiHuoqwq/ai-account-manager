import { useEffect, useState } from "react";

export interface Person {
  id: number;
  email: string;
  name: string | null;
  department: string | null;
  job_title: string | null;
  role: string;
  is_active: boolean;
  joined_on: string | null;
  left_on: string | null;
}
export interface Device {
  id: number;
  name: string;
  device_number: string;
  device_type: string;
  department: string | null;
  user_id: number | null;
  status: string;
  notes: string | null;
}
export interface Tool {
  id: number;
  name: string;
  vendor: string;
  website_url?: string | null;
  login_url?: string | null;
  is_active: boolean;
}
export interface Account {
  id: number;
  registered_name: string;
  identifier: string;
  tool_id: number;
  tool_name: string;
  status: string;
  shared: boolean;
  owner_user_id: number | null;
  opened_by_user_id: number | null;
  active_user_ids: number[];
  active_device_ids: number[];
  notes: string | null;
}
export interface Subscription {
  id: number;
  account_id: number;
  plan_name: string;
  amount: string;
  currency: string;
  exchange_rate: string | null;
  exchange_rate_date: string | null;
  billing_cycle: string;
  start_date: string;
  next_renewal_date: string;
  status: string;
  payment_notes: string | null;
}
export interface Renewal {
  id: number;
  account_id: number;
  subscription_id: number;
  exchange_rate: string | null;
  exchange_rate_date: string | null;
  amount: string;
  currency: string;
  renewed_at: string;
  next_renewal_date: string;
  notes: string | null;
}
export interface Assignment {
  id: number;
  account_id: number;
  user_id?: number;
  device_id?: number;
  start_date: string;
  end_date: string | null;
  status: string;
  notes: string | null;
}

export const labels: Record<string, string> = {
  active: "使用中",
  inactive: "已停用",
  archived: "已归档",
  retired: "已退役",
  expired: "已到期",
  cancelled: "已取消",
  ended: "已结束",
  monthly: "月付",
  quarterly: "季付",
  annual: "年付",
  laptop: "笔记本",
  desktop: "台式机",
  tablet: "平板",
  phone: "手机",
  other: "其他",
  employee: "员工",
  admin: "管理员",
};
export const today = () =>
  new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Shanghai" }).format(
    new Date(),
  );
export const personName = (people: Person[], id: number | null | undefined) => {
  const person = people.find((p) => p.id === id);
  return person?.name || person?.email || (id ? "成员 #" + id : "未指定");
};
export const money = (amount: string | number, currency: string) =>
  new Intl.NumberFormat("zh-CN", { style: "currency", currency }).format(
    Number(amount),
  );

export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const response = await fetch("/api/" + path, {
    method,
    credentials: "same-origin",
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (response.status === 401) {
    location.replace("/login");
    throw new Error("登录已过期");
  }
  if (!response.ok) {
    const detail = JSON.stringify(
      (await response.json().catch(() => ({}))).detail || "",
    );
    if (detail.includes("responsible owner"))
      throw new Error("请先为共享账号指定负责人。");
    if (detail.includes("already exists"))
      throw new Error("该记录已存在，请检查后重试。");
    if (detail.includes("on or after"))
      throw new Error("结束或续费日期不能早于开始日期。");
    if (response.status === 404)
      throw new Error("记录不存在或当前账号无权查看。");
    if (response.status === 403) throw new Error("当前账号没有此操作权限。");
    throw new Error(
      response.status === 422
        ? "请核对必填字段、金额和日期。"
        : "操作失败，请刷新后重试。",
    );
  }
  return response.json();
}

export function useResource<T>(key: string, load: () => Promise<T>) {
  const [version, setVersion] = useState(0);
  const [state, setState] = useState<{ key: string; data?: T; error?: string }>(
    { key: "" },
  );
  useEffect(() => {
    let current = true;
    load()
      .then((data) => {
        if (current) setState({ key, data });
      })
      .catch((e) => {
        if (current) setState({ key, error: e.message });
      });
    return () => {
      current = false;
    };
  }, [key, version]);
  return {
    ...(state.key === key ? state : {}),
    reload: () => setVersion((v) => v + 1),
  };
}
