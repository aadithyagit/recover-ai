import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import Link from "next/link";
import { LayoutDashboard, CreditCard, Shield, AlertTriangle, Lightbulb, Settings, Activity, Scale } from "lucide-react";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "RecoverAI - Dashboard",
  description: "Premium Fintech SaaS Dashboard",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className={`${inter.className} dark bg-[#0a0e1a] text-gray-100 h-screen flex overflow-hidden`}>
        {/* Sidebar */}
        <aside className="w-64 bg-[#111827] border-r border-gray-800 flex flex-col">
          <div className="p-6 flex items-center justify-between border-b border-gray-800">
            <div className="font-bold text-xl text-blue-500 flex items-center gap-2">
              <Activity className="h-6 w-6" />
              RecoverAI
            </div>
            <span className="text-xs bg-blue-500/20 text-blue-400 px-2 py-1 rounded-full border border-blue-500/30">
              DEMO
            </span>
          </div>
          <nav className="flex-1 p-4 space-y-1 overflow-y-auto">
            <SidebarLink href="/dashboard" icon={LayoutDashboard}>Dashboard</SidebarLink>
            <SidebarLink href="/payments" icon={CreditCard}>Payments</SidebarLink>
            <SidebarLink href="/escalations" icon={AlertTriangle}>Escalations</SidebarLink>
            <SidebarLink href="/insights" icon={Lightbulb}>AI Insights</SidebarLink>
            <SidebarLink href="/audit" icon={Activity}>Audit Trail</SidebarLink>
            <SidebarLink href="/reconciliation" icon={Scale}>Reconciliation</SidebarLink>
            <SidebarLink href="/guardrails" icon={Shield}>Guardrails</SidebarLink>
          </nav>
          <div className="p-4 border-t border-gray-800">
            <SidebarLink href="/settings" icon={Settings}>Demo Settings</SidebarLink>
          </div>
        </aside>

        {/* Main Content */}
        <main className="flex-1 flex flex-col h-screen overflow-hidden">
          <div className="bg-amber-950/60 border-b border-amber-700/60 px-6 py-2 text-xs text-amber-200 flex items-center justify-between">
            <span>
              <strong>SIMULATION MODE:</strong> Synthetic payment data only — no real customer PII or real money moves in this demo.
            </span>
            <span className="font-mono text-amber-300">HMAC + SHA-256 Audit</span>
          </div>
          <header className="h-14 border-b border-gray-800 flex items-center px-6 bg-[#0a0e1a]">
            <h1 className="text-lg font-medium text-gray-200">Admin Console</h1>
          </header>
          <div className="flex-1 overflow-y-auto p-6 bg-[#0a0e1a]">
            {children}
          </div>
        </main>
      </body>
    </html>
  );
}

function SidebarLink({ href, icon: Icon, children }: { href: string; icon: React.ComponentType<{ className?: string }>; children: React.ReactNode }) {
  return (
    <Link 
      href={href} 
      className="flex items-center gap-3 px-3 py-2 text-sm text-gray-400 hover:text-white hover:bg-gray-800/50 rounded-lg transition-colors"
    >
      <Icon className="h-4 w-4" />
      {children}
    </Link>
  );
}
