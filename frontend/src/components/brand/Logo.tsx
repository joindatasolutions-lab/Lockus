import { useState } from "react";
export function Logo() {
  const [failed, setFailed] = useState(false);
  return failed ? <strong>LOCKUS</strong> : <img src="/brand/lockus-logo.png" alt="LOCKUS" width="160" height="72" onError={() => setFailed(true)} />;
}
