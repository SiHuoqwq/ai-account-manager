import { useNavigate } from "react-router-dom";
import { useState, type FormEvent } from "react";
import { useAuth } from "../features/auth/AuthProvider";

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    try { await login(email, password); navigate("/"); } catch { setError("Email or password is incorrect."); }
  }

  return (
    <main className="login-page">
      <form className="login-form" onSubmit={submit}>
        <p>Internal AI Account Manager</p>
        <h1>Sign in</h1>
        <label>Email<input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
        <label>Password<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} required /></label>
        {error && <p role="alert">{error}</p>}
        <button type="submit">Sign in</button>
      </form>
    </main>
  );
}
