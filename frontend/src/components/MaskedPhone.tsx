export function MaskedPhone({ phone, role }: { phone: string; role: string }) {
  const masked = role === "viewer" && !phone.includes("x") ? `${phone.slice(0, 3)}${"x".repeat(Math.max(0, phone.length - 7))}${phone.slice(-4)}` : phone;
  return <span className="phone">{masked}</span>;
}
