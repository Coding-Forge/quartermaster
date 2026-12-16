import { useEffect, useId, useRef } from "react";

export function Field({ label, value, change, limit, pattern, multiline = false, required = true, path }: {
  label: string; value: string; change: (value: string) => void;
  limit: number; pattern?: string; multiline?: boolean; required?: boolean; path?: string;
}) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {
    // JSON Schema regexes differ from HTML pattern's Unicode-set syntax.
    input.current?.setCustomValidity(pattern && !new RegExp(pattern, "u").test(value)
      ? "Use the catalog schema's identifier format." : "");
  }, [pattern, value]);
  return <div className="form-field"><label htmlFor={id}>{label}</label>{multiline
    ? <textarea id={id} data-field-path={path} value={value} onChange={event => change(event.target.value)} required={required} maxLength={limit} rows={3} />
    : <input ref={input} id={id} data-field-path={path} value={value} onChange={event => change(event.target.value)} required={required} maxLength={limit} />}
  </div>;
}

export function Choice({ label, value, change, options, placeholder, disabled = false }: {
  label: string; value: string; change: (value: string) => void;
  options: { value: string; label: string }[]; placeholder?: string; disabled?: boolean;
}) {
  const id = useId();
  return <div className="form-field"><label htmlFor={id}>{label}</label>
    <select id={id} required disabled={disabled} value={value} onChange={event => change(event.target.value)}>
      {placeholder !== undefined && <option value="">{placeholder}</option>}
      {options.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
    </select>
  </div>;
}
