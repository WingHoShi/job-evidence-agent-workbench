import { useLayoutEffect, useState } from "react";

export type Appearance = "system" | "light" | "dark";

const STORAGE_KEY = "career-studio-appearance";
const options: { value: Appearance; label: string; mark: string }[] = [
  { value: "system", label: "跟随系统", mark: "◐" },
  { value: "light", label: "浅色", mark: "☼" },
  { value: "dark", label: "深色", mark: "☾" },
];

function readAppearance(): Appearance {
  try {
    const value = window.localStorage.getItem(STORAGE_KEY);
    return value === "light" || value === "dark" ? value : "system";
  } catch {
    return "system";
  }
}

export function AppearanceControl() {
  const [appearance, setAppearance] = useState<Appearance>(readAppearance);

  useLayoutEffect(() => {
    document.documentElement.dataset.appearance = appearance;
    try {
      if (appearance === "system") window.localStorage.removeItem(STORAGE_KEY);
      else window.localStorage.setItem(STORAGE_KEY, appearance);
    } catch {
      // Appearance still applies for this session when storage is unavailable.
    }
  }, [appearance]);

  return (
    <fieldset className="appearance-control" aria-label="外观">
      <legend>外观</legend>
      <div className="appearance-options">
        {options.map((option) => (
          <label className="appearance-option" key={option.value}>
            <input
              type="radio"
              name="appearance"
              value={option.value}
              checked={appearance === option.value}
              onChange={() => setAppearance(option.value)}
            />
            <span className="appearance-option-mark" aria-hidden="true">{option.mark}</span>
            <span>{option.label}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}
