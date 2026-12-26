import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { AppearanceControl } from "./AppearanceControl";

const STORAGE_KEY = "career-studio-appearance";

describe("AppearanceControl", () => {
  beforeEach(() => {
    window.localStorage.clear();
    delete document.documentElement.dataset.appearance;
  });

  afterEach(() => {
    window.localStorage.clear();
    delete document.documentElement.dataset.appearance;
  });

  it("defaults to system appearance and marks the document to follow system CSS", () => {
    render(<AppearanceControl />);

    expect(screen.getByRole("radio", { name: "跟随系统" })).toBeChecked();
    expect(document.documentElement).toHaveAttribute("data-appearance", "system");
    expect(window.localStorage.getItem(STORAGE_KEY)).toBeNull();
  });

  it("persists explicit light and dark choices and restores them after remount", () => {
    const { unmount } = render(<AppearanceControl />);

    fireEvent.click(screen.getByRole("radio", { name: "浅色" }));
    expect(document.documentElement).toHaveAttribute("data-appearance", "light");
    expect(window.localStorage.getItem(STORAGE_KEY)).toBe("light");

    unmount();
    render(<AppearanceControl />);
    expect(screen.getByRole("radio", { name: "浅色" })).toBeChecked();

    fireEvent.click(screen.getByRole("radio", { name: "深色" }));
    expect(document.documentElement).toHaveAttribute("data-appearance", "dark");
    expect(window.localStorage.getItem(STORAGE_KEY)).toBe("dark");
  });

  it("returns to system following when selected and clears the stored override", () => {
    window.localStorage.setItem(STORAGE_KEY, "dark");
    render(<AppearanceControl />);

    fireEvent.click(screen.getByRole("radio", { name: "跟随系统" }));
    expect(document.documentElement).toHaveAttribute("data-appearance", "system");
    expect(window.localStorage.getItem(STORAGE_KEY)).toBeNull();
  });

  it("exposes native radio controls for keyboard navigation", () => {
    render(<AppearanceControl />);
    const system = screen.getByRole("radio", { name: "跟随系统" });
    system.focus();
    expect(system).toHaveFocus();
    expect(screen.getByRole("group", { name: "外观" })).toContainElement(system);
  });
});
