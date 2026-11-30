import { useEffect, useRef, useState, type ReactNode } from "react";
import { labels } from "./data";

export interface Field {
  name: string;
  label: string;
  type?: string;
  required?: boolean;
  options?: [string, string][];
  value?: string | number | null;
  min?: string;
  minLength?: number;
  maxLength?: number;
  step?: string;
}
export type Values = Record<string, string>;
export const choices = (keys: string[]): [string, string][] =>
  keys.map((k) => [k, labels[k] || k]);
export function Editor({
  title,
  fields,
  onSave,
  onClose,
  description,
}: {
  title: string;
  fields: Field[];
  onSave: (values: Values) => Promise<unknown>;
  onClose: () => void;
  description?: string;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return (
    <dialog
      className="ledger-dialog"
      ref={ref}
      aria-labelledby="editor-title"
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) onClose();
      }}
    >
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          if (busy) return;
          const values = Object.fromEntries(
            new FormData(e.currentTarget),
          ) as Values;
          setError("");
          setBusy(true);
          try {
            await onSave(values);
            onClose();
          } catch (err) {
            setError(err instanceof Error ? err.message : "保存失败，请重试。");
            setBusy(false);
          }
        }}
      >
        <header>
          <h2 id="editor-title">{title}</h2>
          <button
            type="button"
            disabled={busy}
            aria-label="关闭"
            onClick={onClose}
          >
            ×
          </button>
        </header>
        {description && <p>{description}</p>}
        <div className="ledger-fields">
          {fields.map((f) => (
            <label key={f.name}>
              {f.label}
              {f.required && <span aria-hidden="true"> *</span>}
              {f.options ? (
                <select
                  name={f.name}
                  required={f.required}
                  defaultValue={f.value ?? ""}
                >
                  <option value="">{f.required ? "请选择" : "未指定"}</option>
                  {f.options.map(([v, label]) => (
                    <option value={v} key={v}>
                      {label}
                    </option>
                  ))}
                </select>
              ) : f.type === "textarea" ? (
                <textarea name={f.name} rows={3} defaultValue={f.value ?? ""} />
              ) : (
                <input
                  name={f.name}
                  type={f.type || "text"}
                  defaultValue={f.value ?? ""}
                  required={f.required}
                  min={f.min}
                  minLength={f.minLength}
                  maxLength={f.maxLength}
                  step={f.step}
                  autoComplete={f.type === "password" ? "new-password" : "off"}
                />
              )}
            </label>
          ))}
        </div>
        {error && (
          <p className="ledger-error" role="alert">
            {error}
          </p>
        )}
        <footer>
          <button type="button" disabled={busy} onClick={onClose}>
            取消
          </button>
          <button className="ledger-primary" disabled={busy}>
            {busy ? "提交中…" : "确认" + (fields.length ? "保存" : "归档")}
          </button>
        </footer>
      </form>
    </dialog>
  );
}
export function PageHead({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle?: string;
  children?: ReactNode;
}) {
  return (
    <header className="ledger-head">
      <div>
        <h1>{title}</h1>
        {subtitle && <p>{subtitle}</p>}
      </div>
      <div className="ledger-actions">{children}</div>
    </header>
  );
}
export function Badge({ value }: { value: string }) {
  return (
    <span className={"ledger-badge " + value}>{labels[value] || value}</span>
  );
}
export function Table({
  heads,
  rows,
  empty = "暂无记录",
}: {
  heads: string[];
  rows: ReactNode[][];
  empty?: string;
}) {
  return (
    <div className="ledger-table">
      <table>
        <thead>
          <tr>
            {heads.map((h) => (
              <th key={h}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {row.map((cell, j) => (
                <td key={j}>{cell}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length === 0 && <div className="ledger-empty">{empty}</div>}
    </div>
  );
}
export function Filter({
  name,
  value,
  onChange,
  options,
}: {
  name: string;
  value: string;
  onChange: (v: string) => void;
  options: [string, string][];
}) {
  return (
    <select
      aria-label={name}
      value={value}
      onChange={(e) => onChange(e.target.value)}
    >
      <option value="">{name}</option>
      {options.map(([v, label]) => (
        <option key={v} value={v}>
          {label}
        </option>
      ))}
    </select>
  );
}
export function LoadState({
  error,
  reload,
}: {
  error?: string;
  reload: () => void;
}) {
  return (
    <div className="ledger-empty" role="status">
      {error || "正在读取台账…"}{" "}
      {error && <button onClick={reload}>重新加载</button>}
    </div>
  );
}
export function Search({
  value,
  onChange,
  placeholder,
}: {
  value: string;
  onChange: (v: string) => void;
  placeholder: string;
}) {
  return (
    <input
      type="search"
      aria-label={placeholder}
      placeholder={placeholder}
      value={value}
      onChange={(e) => onChange(e.target.value)}
    />
  );
}
