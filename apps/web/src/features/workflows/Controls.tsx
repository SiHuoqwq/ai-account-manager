import type { FormEvent } from "react";
import type { Choice, Payload } from "./api";

export function Select({ label, name, options, required = true, initial = "", onChange }: {
  label: string; name: string; options: Choice[]; required?: boolean; initial?: string | number;
  onChange?: (value: string) => void;
}) {
  return <label>{label}<select aria-label={label} name={name} required={required} defaultValue={initial}
    onChange={event => onChange?.(event.target.value)}>
    <option value="">{required ? "请选择" : "无"}</option>
    {options.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
  </select></label>;
}

export function fields(event: FormEvent<HTMLFormElement>): Payload {
  event.preventDefault();
  const result: Payload = {};
  new FormData(event.currentTarget).forEach((value, key) => {
    if (value !== "") result[key] = key.endsWith("_id") ? Number(value) : String(value);
  });
  return result;
}
