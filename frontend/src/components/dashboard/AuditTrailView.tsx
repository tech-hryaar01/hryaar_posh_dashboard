'use client';

import React from 'react';
import { History, Shield, Terminal, Clock, CheckCircle } from 'lucide-react';
import { formatDateTimeShort, formatTimeAgo } from '@/lib/dateUtils';

interface AuditTrailViewProps {
  logs: Array<{
    id: string;
    action: string;
    details: string;
    user_email: string;
    created_at: string;
  }>;
}

export const AuditTrailView: React.FC<AuditTrailViewProps> = ({ logs }) => {
  return (
    <div className="space-y-6">
      <div className="bg-white rounded-2xl p-6 sm:p-7 border border-slate-200/80 shadow-[0_4px_20px_rgba(0,0,0,0.03)]">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-5 border-b border-slate-100 gap-4 mb-5">
          <div className="flex items-center gap-3">
            <div className="w-11 h-11 rounded-xl bg-slate-900 text-white flex items-center justify-center shadow-xs shrink-0">
              <History className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2 mb-1">
                <span className="px-2.5 py-0.5 rounded-full text-xs font-bold uppercase tracking-wider bg-slate-100 text-slate-700 border border-slate-200 shrink-0">
                  Compliance Audit Trail
                </span>
              </div>
              <h2 className="text-xl sm:text-2xl font-bold text-slate-900 tracking-tight leading-snug">
                Statutory Audit Logs &amp; Immutable Event Stream
              </h2>
              <p className="text-xs text-slate-500 font-medium mt-0.5">
                Cryptographic, timestamped log of all policy modifications, CSV imports, and user access.
              </p>
            </div>
          </div>
          <span className="text-xs font-mono font-bold bg-slate-100 text-slate-700 px-3 py-1.5 rounded-xl border border-slate-200 shrink-0 self-start sm:self-auto">
            Real-Time Stream
          </span>
        </div>

        {logs.length === 0 ? (
          <div className="py-12 text-center text-slate-500 font-medium flex flex-col items-center justify-center space-y-2">
            <div className="w-12 h-12 rounded-full bg-slate-100 text-slate-600 flex items-center justify-center border border-slate-200 shadow-xs">
              <History className="w-6 h-6" />
            </div>
            <div className="text-sm font-semibold text-slate-800">Audit Stream Ready</div>
            <p className="text-xs text-slate-400 max-w-sm">
              All compliance events, policy updates, and employee operations are cryptographically journaled here.
            </p>
          </div>
        ) : (
          <div className="space-y-3">
            {logs.map((log) => (
              <div
                key={log.id}
                className="p-4 rounded-xl border border-slate-200/80 bg-slate-50/50 hover:bg-white transition-all flex flex-col md:flex-row md:items-center justify-between gap-3 text-xs"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-bold text-[10px] uppercase bg-blue-50 text-blue-700 border border-blue-200/70 px-2 py-0.5 rounded">
                      {log.action}
                    </span>
                    <span className="font-semibold text-slate-700">{log.user_email || 'System Daemon'}</span>
                  </div>
                  <div className="text-slate-600 font-medium">{log.details}</div>
                </div>

                <div className="text-slate-400 font-mono text-[11px] shrink-0 flex items-center gap-2">
                  <div className="flex items-center gap-1.5 bg-slate-100 px-2.5 py-1 rounded-md text-slate-600">
                    <Clock className="w-3.5 h-3.5 text-slate-500" />
                    <span>{formatDateTimeShort(log.created_at)}</span>
                  </div>
                  <span className="text-[10px] font-semibold text-blue-600 bg-blue-50 px-2 py-0.5 rounded-full border border-blue-200/60">
                    {formatTimeAgo(log.created_at)}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
