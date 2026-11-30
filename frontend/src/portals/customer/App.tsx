import { lazy, Suspense, useState, useEffect } from "react";
import { Drawer, Layout, Menu, Spin, Result } from "antd";
import { BarChart3, BookOpen, CheckCircle2, Flag, Gauge, History, Layers, List } from "lucide-react";
import { useQuery, QueryClientProvider } from "@tanstack/react-query";
import { createQueryClient } from "@shared/query/queryClient";
import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
  useNavigate,
  useLocation,
} from "react-router";
import { initKeycloak, logout, startSessionKeepAlive } from "@shared/api/keycloak";
import ProjectScopedRoute from "@shared/routing/ProjectScopedRoute";
import RequireRole from "@shared/routing/RequireRole";
import PageSkeleton from "@shared/components/PageSkeleton";
import AppHeader from "@shared/components/AppHeader";
import api from "@shared/api/client";
import type { UserRecord } from "@shared/types";

const CustomerProjectKPIDashboard = lazy(() => import("./pages/CustomerProjectKPIDashboard"));
const CustomerStaffProductivityDashboard = lazy(() => import("./pages/CustomerStaffProductivityDashboard"));
const RecordHistory = lazy(() => import("../digitizing/pages/RecordHistory"));
const QCWorkspace = lazy(() => import("./pages/QCWorkspace"));
const CustomerLotManager = lazy(() => import("./pages/CustomerLotManager"));
const LotQcReview = lazy(() => import("./pages/LotQcReview"));
const CustomerFlaggedRecords = lazy(() => import("./pages/CustomerFlaggedRecords"));
const CustomerQcBatches = lazy(() => import("./pages/CustomerQcBatches"));
const Help = lazy(() => import("@shared/components/HelpPage"));

const { Sider, Content } = Layout;
const queryClient = createQueryClient();

// Lots, Project KPIs, and Record History are supervisor-only — a QC agent's
// job is working the QC Workspace queue, not managing lots or reviewing
// project-wide history. The backend enforces the same restriction on the
// underlying endpoints (see routers/lots.py, records.py) — this is UI
// convenience, not the actual access boundary.
const SUPERVISOR_ITEMS = [
  { key: "/lots", label: "Lots", icon: <List size={16} /> },
  { key: "/qc-batches", label: "QC Batches", icon: <Layers size={16} /> },
  { key: "/kpis", label: "Project KPIs", icon: <BarChart3 size={16} /> },
  { key: "/staff-productivity", label: "Staff Productivity", icon: <Gauge size={16} /> },
  { key: "/history", label: "Record History", icon: <History size={16} /> },
  { key: "/flagged-records", label: "Flagged Records", icon: <Flag size={16} /> },
];

const QC_ITEMS = [{ key: "/qc", label: "QC Workspace", icon: <CheckCircle2 size={16} /> }];

// Help is for everyone; the backend picks the manuals for the user's role.
const HELP_ITEMS = [{ key: "/help", label: "Help", icon: <BookOpen size={16} /> }];

const FULL_BLEED_ROUTES = new Set(["/qc", "/help"]);
// Workspace pages with a path parameter.
const FULL_BLEED_PATTERNS = [/^\/lots\/\d+\/review$/];

function getSubdomain(): string | null {
  const parts = window.location.hostname.split(".");
  return parts.length >= 2 ? parts[0] : null;
}

function AppInner() {
  const [siderCollapsed, setSiderCollapsed] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();

  const { data: user, isLoading: userLoading } = useQuery<UserRecord>({
    queryKey: ["me"],
    queryFn: () => api.get("/users/me").then((r) => r.data),
  });

  if (userLoading || !user) return <Spin fullscreen tip="Loading profile..." />;

  const isSupervisor = user.role === "customer_supervisor";
  const navItems = [...QC_ITEMS, ...(isSupervisor ? SUPERVISOR_ITEMS : []), ...HELP_ITEMS];

  const isWorkspacePage =
    FULL_BLEED_ROUTES.has(location.pathname) || FULL_BLEED_PATTERNS.some((re) => re.test(location.pathname));

  return (
    <Layout style={{ minHeight: "100vh" }}>
      <AppHeader
        portalLabel="Customer Portal"
        userName={user.full_name}
        onSignOut={logout}
        mobileNavOpen={mobileNavOpen}
        onToggleMobileNav={() => setMobileNavOpen((v) => !v)}
      />
      <Layout>
        <Sider
          className="docmate-desktop-sider"
          width={220}
          collapsedWidth={64}
          collapsible
          collapsed={siderCollapsed}
          onCollapse={(v) => setSiderCollapsed(v)}
          theme="light"
        >
          <Menu
            mode="inline"
            selectedKeys={[location.pathname]}
            items={navItems}
            onClick={({ key }) => navigate(`${key}${location.search}`)}
            style={{ paddingTop: 8 }}
          />
        </Sider>

        <Drawer
          placement="left"
          open={mobileNavOpen}
          onClose={() => setMobileNavOpen(false)}
          closable={false}
          width={260}
          styles={{ body: { padding: 0 } }}
        >
          <Menu
            mode="inline"
            selectedKeys={[location.pathname]}
            items={navItems}
            onClick={({ key }) => {
              navigate(`${key}${location.search}`);
              setMobileNavOpen(false);
            }}
            style={{ paddingTop: 8 }}
          />
        </Drawer>

        <Content
          className={isWorkspacePage ? undefined : "docmate-content-pad"}
          style={{ padding: isWorkspacePage ? 0 : undefined }}
        >
          <Suspense fallback={<PageSkeleton />}>
            <Routes>
              <Route path="/" element={<Navigate to="/qc" replace />} />
              <Route
                path="/lots"
                element={
                  <RequireRole allow={isSupervisor}>
                    <ProjectScopedRoute>
                      {(projectId) => (
                        <CustomerLotManager projectId={projectId} role={user.role} />
                      )}
                    </ProjectScopedRoute>
                  </RequireRole>
                }
              />
              <Route
                path="/lots/:lotId/review"
                element={
                  <RequireRole allow={isSupervisor}>
                    <LotQcReview />
                  </RequireRole>
                }
              />
              <Route
                path="/qc-batches"
                element={
                  <RequireRole allow={isSupervisor}>
                    <ProjectScopedRoute>
                      {(projectId) => <CustomerQcBatches projectId={projectId} />}
                    </ProjectScopedRoute>
                  </RequireRole>
                }
              />
              <Route path="/qc" element={<QCWorkspace />} />
              <Route path="/help" element={<Help />} />
              <Route
                path="/kpis"
                element={
                  <RequireRole allow={isSupervisor}>
                    <ProjectScopedRoute>
                      {(projectId) => <CustomerProjectKPIDashboard projectId={projectId} />}
                    </ProjectScopedRoute>
                  </RequireRole>
                }
              />
              <Route
                path="/staff-productivity"
                element={
                  <RequireRole allow={isSupervisor}>
                    <ProjectScopedRoute>
                      {(projectId) => (
                        <CustomerStaffProductivityDashboard projectId={projectId} />
                      )}
                    </ProjectScopedRoute>
                  </RequireRole>
                }
              />
              <Route
                path="/history"
                element={
                  <RequireRole allow={isSupervisor}>
                    <ProjectScopedRoute>
                      {(projectId) => <RecordHistory projectId={projectId} />}
                    </ProjectScopedRoute>
                  </RequireRole>
                }
              />
              <Route
                path="/flagged-records"
                element={
                  <RequireRole allow={isSupervisor}>
                    <ProjectScopedRoute>
                      {(projectId) => <CustomerFlaggedRecords projectId={projectId} />}
                    </ProjectScopedRoute>
                  </RequireRole>
                }
              />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </Content>
      </Layout>
    </Layout>
  );
}

type AppState = "loading" | "ready" | "error";

export default function App() {
  const [state, setState] = useState<AppState>("loading");
  const [errorMsg, setErrorMsg] = useState<string>("");

  useEffect(() => {
    const subdomain = getSubdomain();
    if (!subdomain) {
      setErrorMsg("No customer subdomain detected in the URL.");
      setState("error");
      return;
    }

    fetch(`/api/auth/realm-by-subdomain?subdomain=${encodeURIComponent(subdomain)}`)
      .then((r) => {
        if (!r.ok) throw new Error("not_found");
        return r.json();
      })
      .then(({ realm_slug }: { realm_slug: string }) =>
        initKeycloak(realm_slug, "docmate-cust")
      )
      .then(() => {
        startSessionKeepAlive();
        setState("ready");
      })
      .catch((err) => {
        const msg =
          err.message === "not_found"
            ? `"${subdomain}" is not a recognised customer portal.`
            : "Failed to connect to the authentication service.";
        setErrorMsg(msg);
        setState("error");
      });
  }, []);

  if (state === "loading") return <Spin fullscreen tip="Connecting..." />;

  if (state === "error") {
    return (
      <div style={{ display: "flex", justifyContent: "center", alignItems: "center", minHeight: "100vh" }}>
        <Result status="404" title="Unknown Portal" subTitle={errorMsg} />
      </div>
    );
  }

  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AppInner />
      </BrowserRouter>
    </QueryClientProvider>
  );
}
