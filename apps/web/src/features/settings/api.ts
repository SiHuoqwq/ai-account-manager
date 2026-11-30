export const settingsUrl = "/api/settings";

export async function settingsRequest<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(settingsUrl + path, { credentials: "include", ...options });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const message = response.status === 403 ? "需要管理员权限" :
      response.status === 401 ? "请重新登录" : payload.detail;
    throw new Error(typeof message === "string" ? message : "请求失败，请重试");
  }
  return response.json() as Promise<T>;
}

export function confirmation(body: Record<string, unknown>) {
  return { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...body, confirmed: true }) };
}

export function localTime(time: string) {
  return new Date(time).toLocaleString("zh-CN", { timeZone: "Asia/Shanghai", hour12: false });
}
