'use client';

import React from 'react';
import {
  LayoutDashboard,
  Building2,
  Users2,
  Award,
  FileCheck2,
  BarChart3,
  Sliders,
  LogOut,
  ExternalLink,
  Scale,
  ShieldAlert,
  Palette,
  ArrowLeft,
  Webhook,
  Shield,
  UploadCloud,
  CreditCard,
  X
} from 'lucide-react';
import { CompanyLogo } from '@/components/brand/CompanyLogo';

interface SidebarProps {
  currentTab: string;
  setCurrentTab: (tab: string) => void;
  userRole?: string;
  workspace?: string;
  permissions?: string[];
  companyName?: string;
  logoUrl?: string | null;
  primaryColor?: string;
  sidebarColor?: string;
  partnerName?: string | null;
  partnerLogoUrl?: string | null;
  coBrandingMode?: string | null;
  onLogout: () => void;
  isSuperAdminSupervision?: boolean;
  onReturnToSuperAdmin?: () => void;
  isMobileOpen?: boolean;
  onCloseMobile?: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  currentTab,
  setCurrentTab,
  userRole = 'COMPANY_ADMIN',
  workspace,
  permissions = [],
  companyName = 'Enterprise Organisation',
  logoUrl,
  primaryColor,
  sidebarColor,
  partnerName,
  partnerLogoUrl,
  coBrandingMode = 'CO_BRANDED',
  onLogout,
  isSuperAdminSupervision = false,
  onReturnToSuperAdmin,
  isMobileOpen = false,
  onCloseMobile,
}) => {
  const isWhiteLabel = Boolean(partnerName && coBrandingMode === 'WHITE_LABEL');
  const isCoBranded = Boolean(partnerName && coBrandingMode === 'CO_BRANDED');
  const resolvedSidebarBg = sidebarColor || '#061122';
  const resolvedPrimaryColor = primaryColor || '#2A62FF';
  const displayBrandName = isWhiteLabel ? (partnerName || companyName) : companyName;
  const displayBrandLogo = isWhiteLabel ? (partnerLogoUrl || logoUrl) : logoUrl;
  const canViewGrievances = permissions.includes('ic.grievances.read') || userRole === 'IC_MEMBER';
  const isICWorkspace = workspace === 'IC_WORKSPACE' || userRole === 'IC_MEMBER';
  const isBrandingAdmin = ['SUPER_ADMIN', 'PLATFORM_ADMIN', 'PARTNER_ADMIN', 'MIDDLEMAN_ADMIN'].includes(userRole) || isSuperAdminSupervision;

  const navSections = isICWorkspace
    ? [
        {
          group: 'Confidential IC Redressal',
          items: [
            { id: 'complaints', label: 'Complaints Register', icon: ShieldAlert, badge: 'Sec 11' },
            { id: 'ic-members', label: 'Internal Committee', icon: Scale, badge: 'Sec 4' },
            { id: 'compliance', label: 'Compliance Centre', icon: FileCheck2 },
          ],
        },
      ]
    : [
        {
          group: 'HR Compliance Analytics',
          items: [
            { id: 'dashboard', label: 'Dashboard Pulse', icon: LayoutDashboard, badge: 'Live' },
            { id: 'employees', label: 'Employee Audit Roster', icon: Users2 },
            { id: 'roster-requests', label: 'Roster Upload & Requests', icon: UploadCloud, badge: 'New' },
          ],
        },
        {
          group: 'Administration & Operations',
          items: [
            { id: 'billing', label: 'Employee Credits & Plans', icon: CreditCard },
            { id: 'settings', label: 'Organisation Settings', icon: Sliders },
            ...(isBrandingAdmin
              ? [{ id: 'branding', label: 'Branding & Themes', icon: Palette, badge: 'Admin' }]
              : []),
          ],
        },
      ];

  return (
    <>
      {/* Mobile Drawer Backdrop */}
      {isMobileOpen && (
        <div
          className="fixed inset-0 bg-black/60 backdrop-blur-xs z-40 md:hidden transition-opacity"
          onClick={onCloseMobile}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 w-[270px] h-screen text-slate-100 flex flex-col justify-between border-r border-slate-800/80 select-none shrink-0 overflow-hidden transition-transform duration-300 md:relative md:translate-x-0 ${
          isMobileOpen ? 'translate-x-0 shadow-2xl' : '-translate-x-full md:translate-x-0'
        }`}
        style={{ backgroundColor: resolvedSidebarBg }}
      >
        <div className="relative z-10 flex flex-col h-full overflow-y-auto">
          {/* Brand Header */}
          <div className="px-5 py-4 border-b border-slate-800/80 flex items-center justify-between">
            <div className="flex items-center gap-3 min-w-0 flex-1">
              <CompanyLogo
                name={displayBrandName}
                logoUrl={displayBrandLogo}
                primaryColor={resolvedPrimaryColor}
                size="md"
              />
              <div className="min-w-0 flex-1">
                <div className="font-bold text-slate-100 text-sm tracking-tight truncate" title={displayBrandName}>
                  {displayBrandName}
                </div>
                <span className="text-[11px] block font-medium text-slate-400 mt-0.5 truncate" title={isWhiteLabel ? `${companyName}` : isCoBranded ? `Managed by ${partnerName}` : 'Compliance Portal'}>
                  {isWhiteLabel
                    ? `${companyName}`
                    : isCoBranded
                    ? `Managed by ${partnerName}`
                    : 'Compliance Portal'}
                </span>
              </div>
            </div>

            {/* Mobile Close Button */}
            {onCloseMobile && (
              <button
                type="button"
                onClick={onCloseMobile}
                className="md:hidden p-1.5 text-slate-400 hover:text-white hover:bg-white/10 rounded-lg transition-colors cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>

        {/* Supervision Banner */}
        {isSuperAdminSupervision && (
          <div className="mx-4 mt-3 p-3 bg-blue-950/70 border border-blue-500/40 rounded-xl text-white text-xs flex items-center justify-between shadow-xs">
            <span className="text-[11px] font-semibold text-blue-300">
              Admin Inspection Mode
            </span>
            {onReturnToSuperAdmin && (
              <button
                onClick={onReturnToSuperAdmin}
                className="text-[10px] font-bold text-white bg-blue-600 hover:bg-blue-700 px-2.5 py-1 rounded-lg cursor-pointer flex items-center gap-1 shadow-xs transition-colors"
              >
                <ArrowLeft className="w-3 h-3" />
                <span>Exit</span>
              </button>
            )}
          </div>
        )}

        {/* Navigation list */}
        <nav className="p-4 space-y-5 flex-1">
          {navSections.map((sec) => (
            <div key={sec.group}>
              <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400 px-3 mb-2">
                {sec.group}
              </div>
              <div className="space-y-1">
                {sec.items.map((item) => {
                  const Icon = item.icon;
                  const isActive = currentTab === item.id;
                  return (
                    <button
                      key={item.id}
                      onClick={() => {
                        setCurrentTab(item.id);
                        onCloseMobile?.();
                      }}
                      style={
                        isActive
                          ? {
                              backgroundColor: `${resolvedPrimaryColor}24`,
                              borderColor: `${resolvedPrimaryColor}55`,
                              color: '#FFFFFF',
                            }
                          : undefined
                      }
                      className={`w-full flex items-center justify-between px-3.5 py-2.5 text-xs font-medium rounded-xl transition-all cursor-pointer border ${
                        isActive
                          ? 'font-semibold'
                          : 'border-transparent text-slate-300 hover:text-white hover:bg-slate-800/60'
                      }`}
                    >
                      <div className="flex items-center gap-3 min-w-0 flex-1 mr-1.5">
                        <Icon
                          className="w-4 h-4 shrink-0 transition-colors"
                          style={isActive ? { color: resolvedPrimaryColor } : undefined}
                        />
                        <span className="truncate whitespace-nowrap">{item.label}</span>
                      </div>
                      {item.badge && (
                        <span
                          className={`text-[9px] font-bold uppercase px-2 py-0.5 rounded-full shrink-0 whitespace-nowrap ${
                            isActive
                              ? 'bg-blue-500/30 text-blue-200 border border-blue-400/30'
                              : 'bg-slate-800 text-slate-400 border border-slate-700'
                          }`}
                        >
                          {item.badge}
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        {/* Statutory IC Channel & Sign-out */}
        <div
          className="p-4 border-t border-slate-800/80 space-y-3"
          style={{ backgroundColor: resolvedSidebarBg }}
        >
          <div className="p-3 bg-slate-900/90 rounded-2xl border border-slate-800">
            <div className="flex items-center gap-2 mb-1 text-slate-200 text-xs font-semibold">
              <Shield className="w-3.5 h-3.5 text-emerald-400" />
              <span>Statutory IC Channel</span>
            </div>
            <p className="text-[11px] text-slate-400 leading-relaxed mb-2 font-normal">
              Confidential, encrypted statutory channel to Presiding Officer.
            </p>
            <button
              onClick={() => setCurrentTab('complaints')}
              className="inline-flex items-center gap-1.5 text-xs font-medium text-blue-400 hover:text-blue-300 transition-colors cursor-pointer"
            >
              <span>File Inquiry</span>
              <ExternalLink className="w-3 h-3" />
            </button>
          </div>

          {/* User Sign Out */}
          <div className="pt-2 flex items-center justify-between text-xs px-1 border-t border-slate-800">
            <div className="min-w-0 flex-1 mr-2">
              <div className="text-[10px] uppercase font-bold text-slate-500">
                Organization
              </div>
              <div className="text-slate-200 text-xs font-medium truncate" title={companyName}>
                {companyName}
              </div>
            </div>
            <button
              onClick={onLogout}
              title="Sign Out"
              className="p-2 rounded-xl border border-slate-800 text-slate-400 hover:text-white hover:bg-slate-800 transition-all cursor-pointer shrink-0"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    </aside>
    </>
  );
};
