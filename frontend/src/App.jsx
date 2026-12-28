import React, { useEffect, useState } from "react";
import { BrowserRouter, Routes, Route, Link, Navigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { api } from "./api/client";
import { PublicLayout, StaffLayout } from "./components/Layout";
import HomePage from "./pages/HomePage";
import ReportPage from "./pages/ReportPage";
import TrackPage from "./pages/TrackPage";
import CaseStatusPage from "./pages/CaseStatusPage";
import IssuesPage from "./pages/IssuesPage";
import AboutPage from "./pages/AboutPage";
import { SignInPage, ProfilePage, CitizenDashboardPage } from "./pages/CitizenPages";
import LoginPage from "./pages/LoginPage";
import OfficerPage from "./pages/OfficerPage";
import OfficerCasePage from "./pages/OfficerCasePage";
import AdminDashboardPage from "./pages/AdminDashboardPage";
import {
  AdminDemoPage,
  AdminLabPage,
  AdminPoliciesPage,
  AdminStaffPage,
  AdminAuditPage,
} from "./pages/AdminToolsPages";

function NotFoundPage() {
  const { t } = useTranslation();
  return (
    <div className="mx-auto max-w-lg px-4 py-20 text-center space-y-4">
      <h1 className="font-display text-3xl font-extrabold text-[#1B2632]">{t("common.notFoundTitle")}</h1>
      <p className="text-sm text-slate-600">{t("common.notFoundBody")}</p>
      <Link to="/" className="inline-block rounded-xl bg-[#1859C9] px-5 py-2.5 text-sm font-semibold text-white">
        {t("common.goHome")}
      </Link>
    </div>
  );
}

export default function App() {
  const [staff, setStaff] = useState(null);
  const [staffLoaded, setStaffLoaded] = useState(false);
  const [citizen, setCitizen] = useState(null);
  const [chatPrefill, setChatPrefill] = useState("");
  const [chatOpen, setChatOpen] = useState(false);

  useEffect(() => {
    api.get("/api/auth/me").then((r) => setStaff(r.user)).catch(() => {}).finally(() => setStaffLoaded(true));
    api.get("/api/auth/citizen/me").then((r) => setCitizen(r.citizen)).catch(() => {});
  }, []);

  const askAbout = (code) => {
    setChatPrefill(code);
    setChatOpen(true);
  };

  const pub = (el) => (
    <PublicLayout
      citizen={citizen}
      chatPrefillCode={chatPrefill}
      chatOpen={chatOpen}
      onChatClose={() => setChatOpen(false)}
    >
      {el}
    </PublicLayout>
  );

  const staffWrap = (title, el, adminOnly = false) => {
    if (!staffLoaded) return <div className="min-h-screen bg-[#1B2632] text-slate-300 p-8 text-sm">Loading...</div>;
    if (!staff) return <Navigate to="/login" replace />;
    if (adminOnly && staff.role !== "admin") return <Navigate to="/officer" replace />;
    return <StaffLayout staff={staff} title={title}>{el}</StaffLayout>;
  };

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={pub(<HomePage />)} />
        <Route path="/report" element={pub(<ReportPage citizen={citizen} />)} />
        <Route path="/track" element={pub(<TrackPage />)} />
        <Route path="/case/:code" element={pub(<CaseStatusPage onAskAbout={askAbout} />)} />
        <Route path="/issues" element={pub(<IssuesPage />)} />
        <Route path="/about" element={pub(<AboutPage />)} />
        <Route path="/signin" element={pub(<SignInPage onCitizenChange={setCitizen} />)} />
        <Route path="/profile" element={pub(<ProfilePage citizen={citizen} onCitizenChange={setCitizen} />)} />
        <Route path="/me" element={pub(<CitizenDashboardPage />)} />

        <Route path="/login" element={<LoginPage onLogin={setStaff} />} />
        <Route path="/officer" element={staffWrap("Officer Control Room", <OfficerPage />)} />
        <Route path="/officer/cases/:id" element={staffWrap("Case Review", <OfficerCasePage />)} />

        <Route path="/admin" element={staffWrap("Admin Dashboard", <AdminDashboardPage />, true)} />
        <Route path="/admin/demo" element={staffWrap("Demo Tools", <AdminDemoPage />, true)} />
        <Route path="/admin/lab" element={staffWrap("Agent Lab", <AdminLabPage />, true)} />
        <Route path="/admin/policies" element={staffWrap("Policies & Charters", <AdminPoliciesPage />, true)} />
        <Route path="/admin/staff" element={staffWrap("Staff Management", <AdminStaffPage />, true)} />
        <Route path="/admin/audit" element={staffWrap("Audit Log", <AdminAuditPage />, true)} />

        <Route path="*" element={pub(<NotFoundPage />)} />
      </Routes>
    </BrowserRouter>
  );
}
