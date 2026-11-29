// Reusable labelled number input used across the prediction form.
export default function NumberField({ name, label, value, step, onChange }) {
  return (
    <label className="field">
      <span>{label}</span>
      <input
        type="number"
        name={name}
        value={value}
        step={step}
        required
        // Converts the typed text to a number before saving it in state.
        onChange={(e) => onChange(e.target.value === "" ? "" : Number(e.target.value))}
      />
    </label>
  );
}
