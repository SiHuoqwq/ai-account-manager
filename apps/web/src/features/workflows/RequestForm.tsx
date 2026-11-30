import { fields, Select } from "./Controls";
import type { Choice, Mutate } from "./api";

export default function RequestForm({ accounts, mutate }: { accounts: Choice[]; mutate: Mutate }) {
  return <form onSubmit={async event => {
    const form = event.currentTarget;
    const data = fields(event);
    if (await mutate("requests", "POST", data)) form.reset();
  }}>
    <label>申请类型<select name="request_type"><option value="problem">账号问题</option><option value="change">变更申请</option></select></label>
    <Select label="关联账号" name="account_id" options={accounts} required={false}/>
    <label>申请说明<textarea required name="description" maxLength={2000}/></label>
    <button>提交申请</button>
  </form>;
}
