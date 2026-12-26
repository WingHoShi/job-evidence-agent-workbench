import { ReactNode, useEffect, useRef, useState } from "react";
import { Icon } from "../../Icon";
import { ModelSettingsDialog } from "../setup/ModelSettingsDialog";
import { AppearanceControl } from "./AppearanceControl";

export type WorkspacePage = "overview" | "materials" | "audit" | "report" | "interview";

type WorkbenchShellProps = {
  activePage: WorkspacePage;
  children: ReactNode;
  lockedPages?: Partial<Record<WorkspacePage, string>>;
  onNavigate: (page: WorkspacePage) => void;
  taskControls?: ReactNode;
};

const navigation: { id: WorkspacePage; label: string }[] = [
  { id: "overview", label: "任务概览" },
  { id: "materials", label: "材料中心" },
  { id: "audit", label: "证据审计" },
  { id: "report", label: "审计报告" },
  { id: "interview", label: "模拟面试" },
];

export function WorkbenchShell({ activePage, children, lockedPages = {}, onNavigate, taskControls }: WorkbenchShellProps) {
  const [settingsOpen, setSettingsOpen] = useState(false);
  const settingsButton = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(false);
  useEffect(() => {
    if (!settingsOpen && wasOpen.current) settingsButton.current?.focus();
    wasOpen.current = settingsOpen;
  }, [settingsOpen]);
  return (
    <><div className="app-shell" inert={settingsOpen}>
      <aside className="sidebar">
        <div className="brand">
          <strong><Icon name="audit" />Career Studio</strong>
          <span>求职证据审计</span>
        </div>
        {taskControls}
        <nav aria-label="任务导航">
          {navigation.map((item) => {
            const lockedReason = lockedPages[item.id];
            const isActive = activePage === item.id;
            return (
              <div className="nav-item" key={item.id}>
                <button
                  aria-current={isActive ? "page" : undefined}
                  aria-describedby={lockedReason ? `nav-${item.id}-reason` : undefined}
                  aria-disabled={lockedReason ? "true" : undefined}
                  className={`${isActive ? "nav-button active" : "nav-button"}${lockedReason ? " is-locked" : ""}`}
                  onClick={() => { if (!lockedReason) onNavigate(item.id); }}
                  type="button"
                >
                  <Icon name={item.id === "materials" ? "folder" : item.id} />{item.label}
                </button>
                {lockedReason ? <small id={`nav-${item.id}-reason`}>{lockedReason}</small> : null}
              </div>
            );
          })}
        </nav>
        <div className="sidebar-settings">
          <AppearanceControl />
          <button ref={settingsButton} className="nav-button" type="button" aria-haspopup="dialog" onClick={() => setSettingsOpen(true)}><Icon name="settings" />模型设置</button>
        </div>
      </aside>
      <main className="workspace">{children}</main>
    </div>{settingsOpen ? <ModelSettingsDialog onClose={() => setSettingsOpen(false)} /> : null}</>
  );
}
