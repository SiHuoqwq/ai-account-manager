import { useState } from "react";
import {
  api,
  labels,
  money,
  today,
  type Subscription,
  type Renewal,
} from "./data";
import { Editor, Table, Badge, choices, type Field } from "./ui";

export function SubscriptionPanel({
  accountId,
  subscriptions,
  renewals,
  editable,
  reload,
}: {
  accountId: number;
  subscriptions: Subscription[];
  renewals?: Renewal[];
  editable: boolean;
  reload: () => void;
}) {
  const [action, setAction] = useState(""),
    [selected, setSelected] = useState<Subscription>();
  function open(kind: string, sub?: Subscription) {
    setSelected(sub);
    setAction(kind);
  }
  const amount: Field = {
    name: "amount",
    label: "原币金额",
    required: true,
    type: "number",
    min: "0",
    step: "0.01",
    value: selected?.amount,
  };
  const currency: Field = {
    name: "currency",
    label: "币种",
    required: true,
    options: choices(["CNY", "USD", "EUR", "GBP", "JPY", "HKD"]),
    value: selected?.currency || "CNY",
  };
  const fx: Field[] = [
    {
      name: "exchange_rate",
      label: "外币兑人民币汇率",
      type: "number",
      min: "0.00000001",
      step: "any",
      value: selected?.exchange_rate,
    },
    {
      name: "exchange_rate_date",
      label: "汇率日期",
      type: "date",
      value: selected?.exchange_rate_date,
    },
  ];
  const next: Field = {
    name: "next_renewal_date",
    label: "下次续费日期",
    required: true,
    type: "date",
    value: action === "renew" ? undefined : selected?.next_renewal_date,
  };
  return (
    <>
      <section className="ledger-card">
        <div className="ledger-section">
          <h2>订阅套餐</h2>
          {editable && (
            <button onClick={() => open("plan")}>＋ 新增订阅</button>
          )}
        </div>
        <Table
          heads={[
            "套餐",
            "原币金额",
            "月均人民币",
            "下次续费",
            "状态",
            ...(editable ? ["操作"] : []),
          ]}
          rows={subscriptions.map((s) => {
            const rate = s.currency === "CNY" ? 1 : Number(s.exchange_rate);
            return [
              <b>{s.plan_name}</b>,
              money(s.amount, s.currency) + " / " + labels[s.billing_cycle],
              rate
                ? money(
                    (Number(s.amount) * rate) /
                      ({ annual: 12, quarterly: 3 }[s.billing_cycle] || 1),
                    "CNY",
                  )
                : "待补汇率",
              s.next_renewal_date,
              <Badge value={s.status} />,
              ...(editable
                ? [
                    <div className="ledger-actions">
                      {s.status === "active" && (
                        <>
                          <button onClick={() => open("renew", s)}>
                            登记续费
                          </button>
                          <button onClick={() => open("plan", s)}>编辑</button>
                        </>
                      )}
                      <button onClick={() => open("archive", s)}>归档</button>
                    </div>,
                  ]
                : []),
            ];
          })}
        />
      </section>
      {renewals && (
        <section className="ledger-card">
          <div className="ledger-section">
            <h2>续费记录</h2>
          </div>
          <Table
            heads={[
              "登记日期",
              "套餐",
              "原币实付",
              "折合人民币",
              "下次续费",
              "备注",
            ]}
            rows={renewals
              .slice()
              .reverse()
              .map((r) => [
                new Intl.DateTimeFormat("zh-CN", {
                  timeZone: "Asia/Shanghai",
                }).format(new Date(r.renewed_at)),
                subscriptions.find((s) => s.id === r.subscription_id)
                  ?.plan_name || "订阅 #" + r.subscription_id,
                money(r.amount, r.currency),
                r.currency === "CNY"
                  ? money(r.amount, "CNY")
                  : r.exchange_rate && r.exchange_rate_date
                    ? money(Number(r.amount) * Number(r.exchange_rate), "CNY")
                    : "待补汇率",
                r.next_renewal_date,
                r.notes || "—",
              ])}
          />
        </section>
      )}
      {action === "plan" && (
        <Editor
          title={selected ? "编辑订阅" : "新增订阅"}
          onClose={() => setAction("")}
          fields={[
            {
              name: "plan_name",
              label: "套餐名称",
              required: true,
              value: selected?.plan_name,
            },
            {
              name: "billing_cycle",
              label: "计费周期",
              required: true,
              options: choices(["monthly", "quarterly", "annual"]),
              value: selected?.billing_cycle || "monthly",
            },
            amount,
            currency,
            ...fx,
            {
              name: "start_date",
              label: "开始日期",
              required: true,
              type: "date",
              value: selected?.start_date || today(),
            },
            next,
            {
              name: "payment_notes",
              label: "付款说明",
              type: "textarea",
              value: selected?.payment_notes,
            },
          ]}
          onSave={async (v) => {
            if (
              v.currency !== "CNY" &&
              (!v.exchange_rate || !v.exchange_rate_date)
            )
              throw new Error("请填写外币汇率与汇率日期。");
            await api(
              selected ? "subscriptions/" + selected.id : "subscriptions",
              selected ? "PATCH" : "POST",
              {
                ...v,
                account_id: accountId,
                exchange_rate: v.exchange_rate || null,
                exchange_rate_date: v.exchange_rate_date || null,
              },
            );
            reload();
          }}
        />
      )}
      {action === "renew" && selected && (
        <Editor
          title="登记续费"
          onClose={() => setAction("")}
          fields={[
            {
              name: "date",
              label: "付款日期",
              required: true,
              type: "date",
              value: today(),
            },
            amount,
            currency,
            ...fx,
            next,
            { name: "notes", label: "续费备注", type: "textarea" },
          ]}
          onSave={async ({ date, ...v }) => {
            if (
              v.currency !== "CNY" &&
              (!v.exchange_rate || !v.exchange_rate_date)
            )
              throw new Error("请填写外币汇率与汇率日期。");
            await api("subscriptions/" + selected.id + "/renewals", "POST", {
              ...v,
              exchange_rate: v.exchange_rate || null,
              exchange_rate_date: v.exchange_rate_date || null,
              renewed_at: date + "T00:00:00+08:00",
            });
            reload();
          }}
        />
      )}
      {action === "archive" && selected && (
        <Editor
          title="归档订阅"
          description={
            "确认归档「" + selected.plan_name + "」？归档后将停止登记续费。"
          }
          fields={[]}
          onClose={() => setAction("")}
          onSave={async () => {
            await api("subscriptions/" + selected.id, "DELETE");
            reload();
          }}
        />
      )}
    </>
  );
}
