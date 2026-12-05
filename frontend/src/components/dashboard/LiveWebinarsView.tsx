'use client';

import React, { useState, useEffect } from 'react';
import {
  Video,
  Calendar,
  Clock,
  Mail,
  Send,
  BellRing,
  CheckCircle2,
  Users,
  ExternalLink,
  RefreshCw,
  FileSpreadsheet,
  Check,
  Workflow,
  X
} from 'lucide-react';
import { apiClient } from '@/lib/api';
import { useLanguage } from '@/lib/i18n';
import { formatDateTimeShort, formatDate } from '@/lib/dateUtils';

interface Webinar {
  id: string;
  title: string;
  speaker: string;
  session_time: string;
  duration_minutes: number;
  meeting_url?: string | null;
  status: string;
  attendees_count: number;
  auto_reminder_7d_enabled?: boolean;
  auto_reminder_2d_enabled?: boolean;
  reminder_7d_sent_at?: string | null;
  reminder_2d_sent_at?: string | null;
  last_broadcast_email_sent_at?: string | null;
  total_emails_dispatched?: number;
}

interface LiveWebinarsViewProps {
  webinars: Webinar[];
  totalEmployees: number;
  companyName: string;
  onRefresh: () => void;
}

export const LiveWebinarsView: React.FC<LiveWebinarsViewProps> = ({
  webinars,
  totalEmployees,
  companyName,
  onRefresh,
}) => {
  const { t } = useLanguage();
  const [selectedWebinarForBroadcast, setSelectedWebinarForBroadcast] = useState<Webinar | null>(null);
  const [isBroadcasting, setIsBroadcasting] = useState(false);
  const [broadcastSuccessMessage, setBroadcastSuccessMessage] = useState<string | null>(null);
  const [actionLoadingId, setActionLoadingId] = useState<string | null>(null);
  const [reminderToast, setReminderToast] = useState<string | null>(null);
  const [broadcastError, setBroadcastError] = useState<string | null>(null);
  const [mailtoBatches, setMailtoBatches] = useState<{ label: string; href: string; gmailHref: string; count: number }[]>([]);
  const [lastEmailsList, setLastEmailsList] = useState<string[]>([]);
  const [copiedEmails, setCopiedEmails] = useState(false);

  const formatSessionTime = (isoString: string) => formatDateTimeShort(isoString);

  const buildMailtoBatches = (emails: string[], subject: string, body: string) => {
    const BATCH_SIZE = 50;
    const batches: { label: string; href: string; gmailHref: string; count: number }[] = [];
    for (let i = 0; i < emails.length; i += BATCH_SIZE) {
      const slice = emails.slice(i, i + BATCH_SIZE);
      const bcc = encodeURIComponent(slice.join(','));
      const href = `mailto:?bcc=${bcc}&subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
      const gmailHref = `https://mail.google.com/mail/?view=cm&fs=1&bcc=${bcc}&su=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
      batches.push({
        label: emails.length > BATCH_SIZE ? `Batch ${batches.length + 1} (${i + 1}–${i + slice.length})` : `Open in Gmail (${slice.length} BCC)`,
        href,
        gmailHref,
        count: slice.length,
      });
    }
    return batches;
  };

  const handleBroadcastMailAll = async (webinar: Webinar) => {
    setIsBroadcasting(true);
    setBroadcastSuccessMessage(null);
    setBroadcastError(null);
    try {
      const res = await apiClient.post(`/dashboard/webinars/${webinar.id}/mail-all`, {});
      const emails: string[] = res.data?.recipient_emails || [];
      const subject = `PoSH Webinar Invitation: ${webinar.title}`;
      const body = `Hello Team,\n\nYou are invited to attend the statutory PoSH Sensitization Webinar:\n\nSession: ${webinar.title}\nSpeaker: ${webinar.speaker}\nDate & Time: ${formatSessionTime(webinar.session_time)}${webinar.meeting_url ? `\nJoin Link: ${webinar.meeting_url}` : ''}\n\nRegards,\n${companyName} HR & Compliance Team`;

      const batches = buildMailtoBatches(emails, subject, body);
      setMailtoBatches(batches);
      setLastEmailsList(emails);

      if (batches.length > 0 && typeof window !== 'undefined') {
        window.open(batches[0].gmailHref, '_blank', 'noopener,noreferrer');
      }

      setBroadcastSuccessMessage(
        emails.length > 0
          ? `Prepared BCC mailto list for ${emails.length} active employees (${batches.length} batch${batches.length > 1 ? 'es' : ''}).`
          : 'No active employee emails found in the uploaded roster.'
      );
      onRefresh();
    } catch (err: any) {
      setBroadcastError(err.response?.data?.detail || 'Failed to prepare mailto list');
    } finally {
      setIsBroadcasting(false);
    }
  };

  const handleTriggerReminder = async (webinarId: string, reminderType: '7_DAYS' | '2_DAYS') => {
    setActionLoadingId(`${webinarId}-${reminderType}`);
    try {
      const webinar = webinars.find((w) => w.id === webinarId);
      const res = await apiClient.post(`/dashboard/webinars/${webinarId}/trigger-reminders`, {
        reminder_type: reminderType,
        auto_schedule: true,
      });
      const emails: string[] = res.data?.recipient_emails || [];
      const label = reminderType === '7_DAYS' ? '7-Day' : '2-Day';
      const subject = `${label} Reminder: ${webinar?.title || 'PoSH Sensitization Webinar'}`;
      const body = `Hello Team,\n\nThis is a ${label.toLowerCase()} reminder to attend our mandatory PoSH Sensitization Webinar:\n\nSession: ${webinar?.title || 'PoSH Webinar'}\nDate & Time: ${webinar ? formatSessionTime(webinar.session_time) : ''}${webinar?.meeting_url ? `\nJoin Link: ${webinar.meeting_url}` : ''}\n\nRegards,\n${companyName} HR & Compliance Team`;

      const batches = buildMailtoBatches(emails, subject, body);
      setMailtoBatches(batches);
      setLastEmailsList(emails);
      if (batches.length > 0 && typeof window !== 'undefined') {
        window.open(batches[0].gmailHref, '_blank', 'noopener,noreferrer');
      }

      setReminderToast(
        `${label} reminder mailto opened for ${emails.length} active employees (BCC).`
      );
      setTimeout(() => setReminderToast(null), 5000);
      onRefresh();
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to prepare reminder mailto list');
    } finally {
      setActionLoadingId(null);
    }
  };

  return (
    <section className="space-y-6">
      {/* Section Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold uppercase tracking-wider bg-blue-50 text-blue-700 border border-blue-200/60">
              Interactive Sessions &amp; Direct Mail
            </span>
          </div>
          <h2 className="text-xl sm:text-2xl font-bold text-slate-900 tracking-tight">
            {t('webinars.title')}
          </h2>
        </div>

        <div className="px-3.5 py-2 bg-white border border-slate-200/80 rounded-xl text-slate-700 text-xs font-semibold flex items-center gap-2 shrink-0 whitespace-nowrap shadow-xs">
          <FileSpreadsheet className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>Active Roster: {totalEmployees.toLocaleString()} Employees</span>
        </div>
      </div>

      {/* Reminder Toast */}
      {reminderToast && (
        <div className="p-3.5 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl text-xs font-medium flex items-center gap-3 shadow-xs">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>{reminderToast}</span>
        </div>
      )}

      {/* SIDE-BY-SIDE 2-BOX GRID: WEBINARS (LEFT) + REMINDERS (RIGHT) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
        {/* LEFT BOX: LIVE WEBINARS + n8n MAIL-TO-LIST */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-5 sm:p-6 shadow-[0_4px_20px_rgba(0,0,0,0.03)] space-y-5">
          <div className="flex items-center justify-between pb-4 border-b border-slate-100">
            <div className="flex items-center gap-2.5">
              <div className="w-9 h-9 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center border border-blue-100">
                <Video className="w-4 h-4" />
              </div>
              <div>
                <h3 className="text-base font-bold text-slate-900">{t('webinars.live_box')}</h3>
                <p className="text-[11px] text-slate-500 font-medium">
                  Statutory PoSH workshops &amp; roster invitations
                </p>
              </div>
            </div>
            <span className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-blue-50 text-blue-700 border border-blue-200/60">
              {webinars?.length || 0} Scheduled
            </span>
          </div>

          {/* n8n Mail-to-List Status (Configured Securely on Backend) */}
          <div className="p-3.5 rounded-xl bg-gradient-to-br from-orange-50/80 to-amber-50/50 border border-orange-200/70 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-xs font-bold text-orange-900">
              <Workflow className="w-4 h-4 text-orange-600 shrink-0" />
              <span>Direct Mailto List (BCC • All CSV Employees)</span>
            </div>
            <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 shrink-0">
              Free • Ready
            </span>
          </div>

          {/* Webinar Cards */}
          <div className="space-y-4">
            {webinars && webinars.length > 0 ? (
              webinars.map((webinar, idx) => (
                <div
                  key={webinar.id}
                  className="p-4 rounded-xl bg-slate-50/70 hover:bg-white border border-slate-200/80 hover:border-blue-300 transition-all space-y-3"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="space-y-1 min-w-0">
                      <div className="flex flex-wrap items-center gap-2 text-[11px] font-medium text-slate-500">
                        <span className="font-bold text-blue-700 bg-blue-50 border border-blue-200/60 rounded px-1.5 py-0.5">
                          Session {idx + 1}
                        </span>
                        <span className="flex items-center gap-1">
                          <Clock className="w-3 h-3" /> {webinar.duration_minutes}m
                        </span>
                        <span className="flex items-center gap-1">
                          <Users className="w-3 h-3" /> {webinar.attendees_count}
                        </span>
                      </div>
                      <h4 className="text-sm font-bold text-slate-900">{webinar.title}</h4>
                      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-600">
                        <span className="flex items-center gap-1 font-semibold text-slate-800">
                          <Calendar className="w-3.5 h-3.5 text-blue-600" />
                          {formatSessionTime(webinar.session_time)}
                        </span>
                        <span>Speaker: <strong className="text-slate-800">{webinar.speaker}</strong></span>
                      </div>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-200/70">
                    {webinar.meeting_url ? (
                      <a
                        href={webinar.meeting_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 text-xs text-blue-600 hover:text-blue-700 underline font-semibold"
                      >
                        <span>Join Link</span>
                        <ExternalLink className="w-3 h-3" />
                      </a>
                    ) : (
                      <span className="text-[11px] text-slate-400">No join link set</span>
                    )}

                    <button
                      type="button"
                      onClick={() => setSelectedWebinarForBroadcast(webinar)}
                      className="px-3.5 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-xs font-bold shadow-xs transition-all active:scale-95 cursor-pointer flex items-center gap-1.5"
                    >
                      <Mail className="w-3.5 h-3.5" />
                      <span>Mail All Employees</span>
                    </button>
                  </div>

                  {webinar.last_broadcast_email_sent_at && (
                    <div className="text-[11px] text-emerald-700 flex items-center gap-1.5">
                      <Check className="w-3.5 h-3.5 text-emerald-600" />
                      <span>
                        Last broadcast: {formatDate(webinar.last_broadcast_email_sent_at)} &bull;{' '}
                        {webinar.total_emails_dispatched || totalEmployees} sent
                      </span>
                    </div>
                  )}
                </div>
              ))
            ) : (
              <div className="p-8 text-center rounded-xl border border-dashed border-slate-200 text-xs text-slate-500">
                No upcoming webinars scheduled for {companyName}.
              </div>
            )}
          </div>
        </div>

        {/* RIGHT BOX: AUTOMATED REMINDERS + n8n MAIL-TO-LIST */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-5 sm:p-6 shadow-[0_4px_20px_rgba(0,0,0,0.03)] space-y-5">
          <div className="flex items-center justify-between pb-4 border-b border-slate-100">
            <div className="flex items-center gap-2.5">
              <div className="w-9 h-9 rounded-xl bg-amber-50 text-amber-600 flex items-center justify-center border border-amber-100">
                <BellRing className="w-4 h-4" />
              </div>
              <div>
                <h3 className="text-base font-bold text-slate-900">{t('webinars.reminders_box')}</h3>
                <p className="text-[11px] text-slate-500 font-medium">
                  7-Day &amp; 2-Day prior reminder mailers to employee list
                </p>
              </div>
            </div>
            <span className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-amber-50 text-amber-700 border border-amber-200/60">
              Auto-Armed
            </span>
          </div>

          {/* n8n Mail-to-List Status (Reminders — Configured Securely on Backend) */}
          <div className="p-3.5 rounded-xl bg-gradient-to-br from-orange-50/80 to-amber-50/50 border border-orange-200/70 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-xs font-bold text-orange-900">
              <Workflow className="w-4 h-4 text-orange-600 shrink-0" />
              <span>Direct Mailto List (BCC • All CSV Employees)</span>
            </div>
            <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 shrink-0">
              Free • Ready
            </span>
          </div>

          {/* Reminder Controls per Webinar */}
          <div className="space-y-4">
            {webinars && webinars.length > 0 ? (
              webinars.map((webinar, idx) => {
                const hasSent7d = !!webinar.reminder_7d_sent_at;
                const hasSent2d = !!webinar.reminder_2d_sent_at;

                return (
                  <div
                    key={`rem-${webinar.id}`}
                    className="p-4 rounded-xl bg-slate-50/70 border border-slate-200/80 space-y-3"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <h4 className="text-xs font-bold text-slate-800 truncate">
                        Session {idx + 1}: {webinar.title}
                      </h4>
                      <span className="text-[11px] text-slate-500 shrink-0">
                        {formatDate(webinar.session_time)}
                      </span>
                    </div>

                    <div className="space-y-2.5">
                      {/* 7-Day Reminder */}
                      <div className="p-3 bg-white rounded-xl border border-slate-200/90 flex items-center justify-between gap-3">
                        <div className="space-y-0.5 min-w-0">
                          <div className="text-xs font-bold text-slate-800 flex items-center gap-2">
                            <span>7 Days Prior Reminder</span>
                            <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${hasSent7d ? 'bg-emerald-50 text-emerald-700 border-emerald-200/60' : 'bg-amber-50 text-amber-700 border-amber-200/60'}`}>
                              {hasSent7d ? 'Dispatched' : 'Armed'}
                            </span>
                          </div>
                          <div className="text-[11px] text-slate-500">
                            {hasSent7d ? `Sent on ${formatDate(webinar.reminder_7d_sent_at)}` : 'Triggers 7 days before session'}
                          </div>
                        </div>
                        <button
                          type="button"
                          disabled={actionLoadingId === `${webinar.id}-7_DAYS`}
                          onClick={() => handleTriggerReminder(webinar.id, '7_DAYS')}
                          className="px-3 py-1.5 bg-slate-900 hover:bg-slate-800 text-white rounded-lg text-xs font-semibold transition-all cursor-pointer flex items-center gap-1.5 disabled:opacity-50 shrink-0"
                        >
                          {actionLoadingId === `${webinar.id}-7_DAYS` ? (
                            <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                          ) : (
                            <Send className="w-3.5 h-3.5" />
                          )}
                          <span>Send Now</span>
                        </button>
                      </div>

                      {/* 2-Day Reminder */}
                      <div className="p-3 bg-white rounded-xl border border-slate-200/90 flex items-center justify-between gap-3">
                        <div className="space-y-0.5 min-w-0">
                          <div className="text-xs font-bold text-slate-800 flex items-center gap-2">
                            <span>2 Days Prior Reminder</span>
                            <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${hasSent2d ? 'bg-emerald-50 text-emerald-700 border-emerald-200/60' : 'bg-amber-50 text-amber-700 border-amber-200/60'}`}>
                              {hasSent2d ? 'Dispatched' : 'Armed'}
                            </span>
                          </div>
                          <div className="text-[11px] text-slate-500">
                            {hasSent2d ? `Sent on ${formatDate(webinar.reminder_2d_sent_at)}` : 'Triggers 2 days before session'}
                          </div>
                        </div>
                        <button
                          type="button"
                          disabled={actionLoadingId === `${webinar.id}-2_DAYS`}
                          onClick={() => handleTriggerReminder(webinar.id, '2_DAYS')}
                          className="px-3 py-1.5 bg-slate-900 hover:bg-slate-800 text-white rounded-lg text-xs font-semibold transition-all cursor-pointer flex items-center gap-1.5 disabled:opacity-50 shrink-0"
                        >
                          {actionLoadingId === `${webinar.id}-2_DAYS` ? (
                            <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                          ) : (
                            <Send className="w-3.5 h-3.5" />
                          )}
                          <span>Send Now</span>
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })
            ) : (
              <div className="p-8 text-center rounded-xl border border-dashed border-slate-200 text-xs text-slate-500">
                Reminder triggers will appear once webinars are scheduled.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Broadcast Confirmation Modal */}
      {selectedWebinarForBroadcast && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-2xl max-w-md w-full p-6 space-y-4">
            <div className="flex items-start justify-between">
              <div className="flex items-center gap-2.5">
                <div className="w-10 h-10 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
                  <Mail className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-base font-bold text-slate-900">Confirm Mail-to-List Dispatch</h3>
                  <p className="text-xs text-slate-500">{selectedWebinarForBroadcast.title}</p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setSelectedWebinarForBroadcast(null)}
                className="p-1.5 text-slate-400 hover:text-slate-600 rounded-lg"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <p className="text-xs text-slate-600 leading-relaxed">
              This will open your email app with all active employees from the uploaded CSV in{' '}
              <strong>BCC</strong> for <strong>{companyName}</strong>.
            </p>

            {broadcastError && (
              <div className="p-3 bg-rose-50 border border-rose-200 text-rose-800 rounded-xl text-xs font-medium">
                {broadcastError}
              </div>
            )}

            {broadcastSuccessMessage && (
              <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl text-xs font-medium space-y-2">
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  <span>{broadcastSuccessMessage}</span>
                </div>
                {mailtoBatches.length > 0 && (
                  <div className="space-y-2 pt-1">
                    <div className="flex flex-wrap gap-2">
                      <a
                        href={mailtoBatches[0].gmailHref}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="px-3 py-1.5 bg-blue-600 text-white hover:bg-blue-700 rounded-lg text-[11px] font-bold"
                      >
                        Open Batch 1 in Gmail Web
                      </a>
                      <button
                        type="button"
                        onClick={() => {
                          navigator.clipboard?.writeText(lastEmailsList.join(', '));
                          setCopiedEmails(true);
                          setTimeout(() => setCopiedEmails(false), 2500);
                        }}
                        className="px-3 py-1.5 bg-slate-900 text-white hover:bg-slate-800 rounded-lg text-[11px] font-bold cursor-pointer"
                      >
                        {copiedEmails ? 'Copied All Emails!' : `Copy All Emails (${lastEmailsList.length})`}
                      </button>
                    </div>
                    {mailtoBatches.length > 1 && (
                      <div className="max-h-36 overflow-y-auto flex flex-wrap gap-1.5 pt-1 border-t border-emerald-200/70">
                        {mailtoBatches.map((b, i) => (
                          <a
                            key={i}
                            href={b.gmailHref}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="px-2.5 py-1 bg-white border border-emerald-300 text-emerald-800 hover:bg-emerald-100 rounded-lg text-[11px] font-semibold"
                          >
                            Gmail {b.label}
                          </a>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            <div className="flex items-center justify-end gap-2.5 pt-2">
              <button
                type="button"
                onClick={() => setSelectedWebinarForBroadcast(null)}
                className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-xl"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={isBroadcasting}
                onClick={() => handleBroadcastMailAll(selectedWebinarForBroadcast)}
                className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold rounded-xl flex items-center gap-2 disabled:opacity-50 cursor-pointer"
              >
                {isBroadcasting ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
                <span>{isBroadcasting ? 'Dispatching...' : 'Send Mail to List'}</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
