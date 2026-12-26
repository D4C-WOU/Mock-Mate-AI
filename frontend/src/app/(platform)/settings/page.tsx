"use client";

import { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import { useAuth } from "@/context/AuthContext";
import apiFetch from "@/lib/api";
import { toast, success, error } from "@/lib/toast";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Switch } from "@/components/ui/switch";
import { User, Mail, Shield, LogOut, LayoutDashboard } from "lucide-react";
import type { UserResponse, UpdateCandidateProfileRequest } from "@/types/api";

function cn(...classes: (string | undefined | null | boolean)[]): string {
  return classes.filter(Boolean).join(" ");
}

export default function SettingsPage() {
  const { user, logout, isAuthenticated, loading: authLoading } = useAuth();
  const [saving, setSaving] = useState(false);
  const [formData, setFormData] = useState<{
    full_name: string;
    experience_level: string;
    professional_summary: string;
  }>({ full_name: "", experience_level: "", professional_summary: "" });
  const [darkMode, setDarkMode] = useState(true);

  useEffect(() => {
    if (user?.candidate_profile) {
      setFormData({
        full_name: user.candidate_profile.full_name,
        experience_level: user.candidate_profile.experience_level ?? "",
        professional_summary: user.candidate_profile.professional_summary ?? "",
      });
    }
  }, [user]);

  const handleUpdate = useCallback(async () => {
    if (!user) return;
    setSaving(true);
    try {
      const payload: UpdateCandidateProfileRequest = {};
      if (formData.full_name) payload.full_name = formData.full_name;
      if (formData.experience_level) payload.experience_level = formData.experience_level;
      if (formData.professional_summary) payload.professional_summary = formData.professional_summary;

      await apiFetch("/api/v1/users/me/profile", {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      success("Profile updated");
    } catch {
      error("Failed to update profile");
    } finally {
      setSaving(false);
    }
  }, [user, formData]);

  if (authLoading || !isAuthenticated || !user) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="flex flex-col items-center gap-3 animate-pulse">
          <div className="h-8 w-24 rounded bg-slate-800" />
          <div className="h-4 w-12 rounded bg-slate-800" />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Settings</h1>
          <p className="text-slate-400">Manage your account and preferences.</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <Card className="border-slate-800">
            <CardHeader>
              <CardTitle>Profile</CardTitle>
            </CardHeader>
            <CardContent className="space-y-5">
              <div className="space-y-2">
                <Label htmlFor="full_name">Full Name</Label>
                <Input
                  id="full_name"
                  value={formData.full_name}
                  onChange={(e) => setFormData({ ...formData, full_name: e.target.value })}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="experience_level">Experience Level</Label>
                <Input
                  id="experience_level"
                  value={formData.experience_level}
                  placeholder="e.g. Entry Level, Mid-Level, Senior"
                  onChange={(e) => setFormData({ ...formData, experience_level: e.target.value })}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="professional_summary">Professional Summary</Label>
                <Textarea
                  id="professional_summary"
                  value={formData.professional_summary}
                  onChange={(e) => setFormData({ ...formData, professional_summary: e.target.value })}
                  rows={4}
                  placeholder="Briefly describe your background..."
                />
              </div>
            </CardContent>
            <CardFooter>
              <Button onClick={handleUpdate} disabled={saving} className="bg-blue-600 hover:bg-blue-700">
                {saving ? "Saving..." : "Save Changes"}
              </Button>
            </CardFooter>
          </Card>

          <Card className="border-slate-800">
            <CardHeader>
              <CardTitle>Account</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center justify-between p-4 rounded bg-slate-900/50 border border-slate-800">
                <div>
                  <p className="text-sm font-medium text-slate-200">{user.email}</p>
                  <p className="text-xs text-slate-500">Account ID: {user.id}</p>
                </div>
                <Badge variant={user.is_active ? "success" : "default"} className="text-xs">
                  {user.is_active ? "Active" : "Inactive"}
                </Badge>
              </div>
              <div className="flex items-center justify-between p-4 rounded bg-slate-900/50 border border-slate-800">
                <div>
                  <p className="text-sm font-medium text-slate-200">Theme</p>
                  <p className="text-xs text-slate-500">Dark mode interface</p>
                </div>
                <Switch checked={darkMode} onCheckedChange={setDarkMode} />
              </div>
            </CardContent>
          </Card>
        </div>

        <div className="space-y-6">
          <Card className="border-slate-800">
            <CardContent className="p-6">
              <div className="flex items-center gap-3">
                <Shield className="h-5 w-5 text-slate-500" />
                <div>
                  <p className="text-sm font-medium text-slate-200">Security</p>
                  <p className="text-xs text-slate-500">Session managed via secure HTTP-only cookie</p>
                </div>
              </div>
            </CardContent>
          </Card>

          <Card className="border-slate-800 border-red-500/20">
            <CardContent className="p-6">
              <Button
                onClick={handleLogout}
                variant="destructive"
                className="w-full flex items-center gap-2"
              >
                <LogOut className="h-4 w-4" /> Sign Out
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );

  async function handleLogout() {
    try {
      await logout();
    } catch {
      // Ignore errors, local state already cleared
    }
  }
}
