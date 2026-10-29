export function AccessDenied({ message, standalone = false }: { message: string; standalone?: boolean }) {
  const content = <><h1>Acceso denegado</h1><p role="alert">{message}</p></>;
  return standalone ? <main>{content}</main> : <section>{content}</section>;
}
