import { useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  ChevronLeft,
  ChevronRight,
  Compass,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Menu,
  PlusCircle,
  User,
  X,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { getUserInitials } from '../../utils/formatters';
import BrandLogo from '../ui/BrandLogo';

const NAV_ITEMS = [
  { to: '/dashboard', label: "Vue d'ensemble", icon: LayoutDashboard },
  { to: '/explore', label: 'Explorer', icon: Compass },
  { to: '/create', label: 'Créer un sondage', icon: PlusCircle },
  { to: '/my-surveys', label: 'Mes sondages', icon: FolderKanban },
  { to: '/analytics', label: 'Analytiques', icon: BarChart3 },
  { to: '/profile', label: 'Profil', icon: User },
];

export default function AppShell({ children }) {
  const { user, isAuthenticated, logout } = useAuth();
  const navigate = useNavigate();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const renderNavLinks = (onNavigate) => (
    <nav aria-label="Navigation principale" className="flex-1 space-y-1.5 px-3 py-4">
      {NAV_ITEMS.map((item) => {
        const Icon = item.icon;
        return (
          <NavLink
            key={item.to}
            to={item.to}
            onClick={onNavigate}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all focus:outline-none focus:ring-2 focus:ring-violet-glow ${
                isActive
                  ? 'bg-gradient-to-r from-violet-primary/90 to-indigo-600/80 text-white shadow-lg shadow-violet-900/40 border border-violet-soft/30'
                  : 'text-ink-muted hover:text-white hover:bg-white/5 border border-transparent'
              }`
            }
          >
            <Icon className="w-5 h-5 shrink-0" />
            {!collapsed && <span className="truncate">{item.label}</span>}
          </NavLink>
        );
      })}
    </nav>
  );

  const renderUserCard = () => {
    if (!isAuthenticated || !user) {
      return (
        <div className="p-3 border-t border-border-subtle">
          <Link
            to="/login"
            className="flex items-center justify-center gap-2 px-3 py-2.5 rounded-xl polaris-glow-btn text-sm font-medium text-white"
          >
            {collapsed ? <User className="w-4 h-4" /> : 'Se connecter'}
          </Link>
        </div>
      );
    }

    return (
      <div className="p-3 border-t border-border-subtle">
        <div
          className={`flex items-center gap-3 rounded-xl bg-white/5 border border-border-subtle p-2.5 ${
            collapsed ? 'justify-center' : ''
          }`}
        >
          <div
            aria-hidden="true"
            className="w-9 h-9 rounded-full bg-gradient-to-br from-violet-500 to-blue-500 flex items-center justify-center text-xs font-bold text-white shrink-0"
          >
            {getUserInitials(user.username)}
          </div>
          {!collapsed && (
            <div className="min-w-0 flex-1">
              <p className="text-sm font-semibold text-white truncate">{user.username}</p>
            </div>
          )}
          {!collapsed && (
            <button
              type="button"
              onClick={handleLogout}
              title="Se déconnecter"
              aria-label="Se déconnecter"
              className="p-1.5 rounded-lg text-ink-muted hover:text-rose-400 hover:bg-white/10 focus:outline-none focus:ring-2 focus:ring-violet-glow"
            >
              <LogOut className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>
    );
  };

  return (
    <div className="min-h-screen flex flex-col lg:flex-row">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden lg:flex flex-col shrink-0 border-r border-border-subtle bg-midnight-deep/85 backdrop-blur-xl transition-all duration-200 ${
          collapsed ? 'w-20' : 'w-64'
        }`}
      >
        <div
          className={`flex items-center h-16 px-4 border-b border-border-subtle ${
            collapsed ? 'justify-center' : 'justify-between'
          }`}
        >
          <Link to="/" aria-label="Accueil POLARIS">
            <BrandLogo compact={collapsed} />
          </Link>
        </div>

        {renderNavLinks()}

        <div className="px-3 pb-2">
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? 'Déplier la barre latérale' : 'Réduire la barre latérale'}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl text-xs font-medium text-ink-muted hover:text-white hover:bg-white/5 border border-border-subtle transition-colors focus:outline-none focus:ring-2 focus:ring-violet-glow"
          >
            {collapsed ? (
              <ChevronRight className="w-4 h-4" />
            ) : (
              <>
                <ChevronLeft className="w-4 h-4" />
                <span>Réduire le menu</span>
              </>
            )}
          </button>
        </div>

        {renderUserCard()}
      </aside>

      {/* Mobile Top Header */}
      <header className="lg:hidden sticky top-0 z-30 flex items-center justify-between h-14 px-4 border-b border-border-subtle bg-midnight-deep/90 backdrop-blur-xl">
        <Link to="/" aria-label="Accueil POLARIS">
          <BrandLogo size="sm" />
        </Link>
        <button
          type="button"
          onClick={() => setMobileOpen(true)}
          aria-label="Ouvrir le menu"
          className="p-2 rounded-xl text-slate-200 hover:bg-white/10 focus:outline-none focus:ring-2 focus:ring-violet-glow"
        >
          <Menu className="w-5 h-5" />
        </button>
      </header>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div
          className="lg:hidden fixed inset-0 z-50 flex bg-black/70 backdrop-blur-sm"
          onClick={() => setMobileOpen(false)}
        >
          <div
            className="w-72 max-w-[85vw] h-full bg-midnight-deep border-r border-border-subtle flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between h-14 px-4 border-b border-border-subtle">
              <BrandLogo size="sm" />
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                aria-label="Fermer le menu"
                className="p-1.5 rounded-lg text-ink-muted hover:text-white"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            {renderNavLinks(() => setMobileOpen(false))}
            {renderUserCard()}
          </div>
        </div>
      )}

      {/* Main Workspace */}
      <main className="flex-1 min-w-0 pb-20 lg:pb-8">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 lg:py-8">
          {children}
        </div>
      </main>

      {/* Mobile Bottom Navigation */}
      <nav
        aria-label="Navigation mobile"
        className="lg:hidden fixed bottom-0 inset-x-0 z-30 border-t border-border-subtle bg-midnight-deep/95 backdrop-blur-xl flex items-center justify-around px-1 py-1.5"
      >
        {NAV_ITEMS.slice(0, 5).map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `flex flex-col items-center gap-0.5 px-2 py-1 rounded-lg text-[10px] font-medium ${
                  isActive ? 'text-violet-soft' : 'text-ink-muted'
                }`
              }
            >
              <Icon className="w-4 h-4" />
              <span className="truncate max-w-[64px]">{item.label}</span>
            </NavLink>
          );
        })}
      </nav>
    </div>
  );
}
