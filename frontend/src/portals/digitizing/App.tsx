import { lazy, Suspense, useState, useEffect } from "react";
import { WorkspaceErrorBoundary } from "@shared/components/WorkspaceErrorBoundary";
import { Drawer, Layout, Menu, Spin } from "antd";
import {
  Archive,
  List,
  Users,
  Gauge,
  BarChart3,
  History,
  FolderOpen,
  Landmark,
  Clock,
  User,
  CheckSquare,
  Flag,
  Radio,
  BookOpen,
} from "lucide-react";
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

const StaffProductivityDashboard = lazy(() => import("./pages/StaffProductivityDashboard"));
const ProjectKPIDashboard = lazy(() => import("./pages/ProjectKPIDashboard"));
const RecordsManagement = lazy(() => import("./pages/RecordsManagement"));
const ProjectsManager = lazy(() => import("./pages/ProjectsManager"));
const UsersManager = lazy(() => import("./pages/UsersManager"));
const StaffAssignment = lazy(() => import("./pages/StaffAssignment"));
const OrganisationsManager = lazy(() => import("./pages/OrganisationsManager"));
const ShiftsManager = lazy(() => import("./pages/ShiftsManager"));
const MyTasks = lazy(() => import("./pages/MyTasks"));
const CabinetManager = lazy(() => import("./pages/CabinetManager"));
const CabinetAssignment = lazy(() => import("./pages/CabinetAssignment"));
const LotManager = lazy(() => import("./pages/LotManager"));
const FlaggedRecords = lazy(() => import("./pages/FlaggedRecords"));
const WhosOnline = lazy(() => import("./pages/WhosOnline"));
const Help = lazy(() => import("@shared/components/HelpPage"));

const { Sider, Content } = Layout;
const qc = createQueryClient();

const SUPERVISOR_PAGES = [
  { key: "/cabinet-assignment", label: "Cabinet Assignment", icon: <Archive size={16} /> },
  { key: "/lots", label: "Lots", icon: <List size={16} /> },
  { key: "/staff-assignment", label: "Staff Assignment", icon: <Users size={16} /> },
  { key: "/productivity", label: "Staff Productivity", icon: <Gauge size={16} /> },
  { key: "/kpis", label: "Project KPIs", icon: <BarChart3 size={16} /> },
  { key: "/records-management", label: "Records Management", icon: <History size={16} /> },
  { key: "/flagged-records", label: "Flagged Records", icon: <Flag size={16} /> },
];

const AGENT_PAGES = [
  { key: "/my-tasks", label: "My Tasks", icon: <CheckSquare size={16} /> },
];

const CABINETS_PAGE = { key: "/cabinets", label: "Cabinets", icon: <Archive size={16} /> };

const ADMIN_PAGES = [
  { key: "/projects", label: "Projects", icon: <FolderOpen size={16} /> },
  CABINETS_PAGE,
  { key: "/organisations", label: "Organisations", icon: <Landmark size={16} /> },
  { key: "/shifts", label: "Shifts", icon: <Clock size={16} /> },
  { key: "/users", label: "Users", icon: <User size={16} /> },
  { key: "/online", label: "Who's Online", icon: <Radio size={16} /> },
];

// Help is for everyone; the backend picks the manuals for the user's role.
const HELP_PAGES = [{ key: "/help", label: "Help", icon: <BookOpen size={16} /> }];

const FULL_BLEED_ROUTES = new Set(["/my-tasks", "/help"]);

function AppInner() {
  const [siderCollapsed, setSiderCollapsed] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();

  const { data: user, isLoading } = useQuery<UserRecord>({
    queryKey: ["me"],
    queryFn: () => api.get("/users/me").then((r) => r.data),
  });

  if (isLoading || !user) return <Spin fullscreen tip="Loading profile..." />;

  const isAdmin = user.role === "admin";
  const isSupervisor = isAdmin || user.role === "de_supervisor";
  const isAgent = user.role === "de_staff";

  const navItems = [
    ...(isSupervisor
      ? [{
          type: "group" as const,
          label: "Operations",
          // Admins reach Cabinets from the Admin group; supervisors see it here
          // (read-only: record history and images, no imports or schema edits).
          children: isAdmin ? SUPERVISOR_PAGES : [...SUPERVISOR_PAGES, CABINETS_PAGE],
        }]
      : []),
    ...(isAgent
      ? [{ type: "group" as const, label: "Workspace", children: AGENT_PAGES }]
      : []),
    ...(isAdmin
      ? [{ type: "group" as const, label: "Admin", children: ADMIN_PAGES }]
      : []),
    { type: "group" as const, label: "Help", children: HELP_PAGES },
  ];

  const isWorkspacePage = FULL_BLEED_ROUTES.has(location.pathname);
  const defaultRoute = isSupervisor ? "/productivity" : "/my-tasks";

  return (
    <Layout style={{ height: "100vh" }}>
      <AppHeader
        portalLabel="Digitizing"
        userName={user.full_name}
        onSignOut={logout}
        mobileNavOpen={mobileNavOpen}
        onToggleMobileNav={() => setMobileNavOpen((v) => !v)}
      />

      <Layout style={{ height: "calc(100vh - 64px)" }}>
        <Sider
          className="docmate-desktop-sider"
          width={220}
          collapsedWidth={64}
          collapsible
          collapsed={siderCollapsed}
          onCollapse={(v) => setSiderCollapsed(v)}
          theme="light"
          style={{ overflow: "auto" }}
        >
          <Menu
            mode="inline"
            selectedKeys={[location.pathname]}
            items={navItems}
            onClick={({ key }) => navigate(`${key}${location.search}`)}
            style={{ height: "100%", borderRight: 0, paddingTop: 8 }}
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
            style={{ borderRight: 0, paddingTop: 8 }}
          />
        </Drawer>

        <Content
          className={isWorkspacePage ? undefined : "docmate-content-pad"}
          style={{
            height: "100%",
            padding: isWorkspacePage ? 0 : undefined,
            overflow: isWorkspacePage ? "hidden" : "auto",
            boxSizing: "border-box",
          }}
        >
          <Suspense fallback={<PageSkeleton />}>
            <Routes>
              <Route path="/" element={<Navigate to={defaultRoute} replace />} />
              <Route path="/help" element={<Help />} />

              <Route
                path="/cabinets"
                element={
                  <RequireRole allow={isSupervisor}>
                    <ProjectScopedRoute>
                      {(projectId) => <CabinetManager projectId={projectId} canManage={isAdmin} />}
                    </ProjectScopedRoute>
                  </RequireRole>
                }
              />
              <Route
                path="/cabinet-assignment"
                element={
                  <RequireRole allow={isSupervisor}>
                    <ProjectScopedRoute>
                      {(projectId) => <CabinetAssignment projectId={projectId} />}
                    </ProjectScopedRoute>
                  </RequireRole>
                }
              />
              <Route
                path="/lots"
                element={
                  <RequireRole allow={isSupervisor}>
                    <ProjectScopedRoute>
                      {(projectId) => <LotManager projectId={projectId} />}
                    </ProjectScopedRoute>
                  </RequireRole>
                }
              />
              <Route
                path="/staff-assignment"
                element={
                  <RequireRole allow={isSupervisor}>
                    <ProjectScopedRoute>
                      {(projectId) => <StaffAssignment projectId={projectId} />}
                    </ProjectScopedRoute>
                  </RequireRole>
                }
              />
              <Route
                path="/productivity"
                element={
                  <RequireRole allow={isSupervisor}>
                    <ProjectScopedRoute>
                      {(projectId) => <StaffProductivityDashboard projectId={projectId} />}
                    </ProjectScopedRoute>
                  </RequireRole>
                }
              />
              <Route
                path="/kpis"
                element={
                  <RequireRole allow={isSupervisor}>
                    <ProjectScopedRoute>
                      {(projectId) => <ProjectKPIDashboard projectId={projectId} />}
                    </ProjectScopedRoute>
                  </RequireRole>
                }
              />
              <Route
                path="/records-management"
                element={
                  <RequireRole allow={isSupervisor}>
                    <ProjectScopedRoute>
                      {(projectId) => <RecordsManagement projectId={projectId} />}
                    </ProjectScopedRoute>
                  </RequireRole>
                }
              />
              <Route
                path="/flagged-records"
                element={
                  <RequireRole allow={isSupervisor}>
                    <ProjectScopedRoute>
                      {(projectId) => <FlaggedRecords projectId={projectId} />}
                    </ProjectScopedRoute>
                  </RequireRole>
                }
              />
              <Route
                path="/my-tasks"
                element={
                  <RequireRole allow={isAgent}>
                    <WorkspaceErrorBoundary>
                      <MyTasks />
                    </WorkspaceErrorBoundary>
                  </RequireRole>
                }
              />
              <Route
                path="/projects"
                element={
                  <RequireRole allow={isAdmin}>
                    <ProjectsManager
                      onOpen={(id) => navigate(`/cabinets?project=${id}`)}
                    />
                  </RequireRole>
                }
              />
              <Route
                path="/organisations"
                element={
                  <RequireRole allow={isAdmin}>
                    <OrganisationsManager />
                  </RequireRole>
                }
              />
              <Route
                path="/shifts"
                element={
                  <RequireRole allow={isAdmin}>
                    <ShiftsManager />
                  </RequireRole>
                }
              />
              <Route
                path="/users"
                element={
                  <RequireRole allow={isAdmin}>
                    <UsersManager />
                  </RequireRole>
                }
              />

              <Route
                path="/online"
                element={
                  <RequireRole allow={isAdmin}>
                    <WhosOnline />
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

export default function App() {
  const [ready, setReady] = useState(false);

  useEffect(() => {
    initKeycloak("doc", "docmate-de")
      .then(() => {
        startSessionKeepAlive();
        setReady(true);
      })
      .catch((err) => console.error("Keycloak init failed:", err));
  }, []);

  if (!ready) return <Spin fullscreen tip="Connecting..." />;

  return (
    <QueryClientProvider client={qc}>
      <BrowserRouter>
        <AppInner />
      </BrowserRouter>
    </QueryClientProvider>
  );
}
