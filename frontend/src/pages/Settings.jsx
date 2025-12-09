import { useState, useEffect } from 'react';
import { useAppContext } from '@/context/AppContext';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/common/Card';
import { Input, Checkbox } from '@/components/common/Input';
import { Button } from '@/components/common/Button';
import { Loading } from '@/components/common/Loading';
import { Modal } from '@/components/common/Modal';
import { useToast } from '@/components/common/Toast';
import { 
  getSearchPreferences, 
  updateSearchPreferences, 
  exportUserData,
  deleteUser 
} from '@/services/api';

export function Settings() {
  const { user, logout } = useAppContext();
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [preferences, setPreferences] = useState({
    role_titles: '',
    locations: '',
    min_salary: '',
    excluded_companies: '',
    keywords: '',
    remote_only: false,
    sources: [],
  });
  const [showExport, setShowExport] = useState(false);
  const [exportData, setExportData] = useState(null);
  const toast = useToast();

  const availableSources = ['remoteok', 'themuse', 'adzuna'];

  useEffect(() => {
    loadPreferences();
  }, []);

  const loadPreferences = async () => {
    try {
      const data = await getSearchPreferences();
      setPreferences({
        role_titles: (data.role_titles || []).join(', '),
        locations: (data.locations || []).join(', '),
        min_salary: data.min_salary || '',
        excluded_companies: (data.excluded_companies || []).join(', '),
        keywords: (data.keywords || []).join(', '),
        remote_only: data.remote_only || false,
        sources: data.sources || [],
      });
    } catch (error) {
      console.log('Preferences not available');
    } finally {
      setLoading(false);
    }
  };

  const handleChange = (field, value) => {
    setPreferences((prev) => ({ ...prev, [field]: value }));
  };

  const toggleSource = (source) => {
    setPreferences((prev) => ({
      ...prev,
      sources: prev.sources.includes(source)
        ? prev.sources.filter((s) => s !== source)
        : [...prev.sources, source],
    }));
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await updateSearchPreferences({
        role_titles: preferences.role_titles.split(',').map((s) => s.trim()).filter(Boolean),
        locations: preferences.locations.split(',').map((s) => s.trim()).filter(Boolean),
        min_salary: preferences.min_salary ? parseInt(preferences.min_salary, 10) : null,
        excluded_companies: preferences.excluded_companies.split(',').map((s) => s.trim()).filter(Boolean),
        keywords: preferences.keywords.split(',').map((s) => s.trim()).filter(Boolean),
        remote_only: preferences.remote_only,
        sources: preferences.sources,
      });
      toast.success('Preferences saved!');
    } catch (error) {
      toast.error(error.message || 'Failed to save preferences');
    } finally {
      setSaving(false);
    }
  };

  const handleExport = async () => {
    try {
      const data = await exportUserData();
      setExportData(JSON.stringify(data, null, 2));
      setShowExport(true);
    } catch (error) {
      toast.error('Failed to export data');
    }
  };

  const handleDeleteAccount = async () => {
    if (!confirm('Are you sure you want to delete your account? This cannot be undone.')) {
      return;
    }

    try {
      await deleteUser();
      toast.success('Account deleted');
      logout();
    } catch (error) {
      toast.error(error.message || 'Failed to delete account');
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-12">
        <Loading text="Loading settings..." />
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-2xl font-bold text-foreground">Settings</h1>
        <p className="text-muted-foreground mt-1">
          Manage your preferences and account
        </p>
      </div>

      {/* Job Search Preferences */}
      <Card>
        <CardHeader>
          <CardTitle>Job Search Preferences</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <Input
            label="Role Titles"
            value={preferences.role_titles}
            onChange={(e) => handleChange('role_titles', e.target.value)}
            placeholder="e.g., Software Engineer, Product Manager"
          />
          <Input
            label="Locations"
            value={preferences.locations}
            onChange={(e) => handleChange('locations', e.target.value)}
            placeholder="e.g., San Francisco, New York, Remote"
          />
          <Input
            label="Minimum Salary"
            type="number"
            value={preferences.min_salary}
            onChange={(e) => handleChange('min_salary', e.target.value)}
            placeholder="e.g., 100000"
          />
          <Input
            label="Excluded Companies"
            value={preferences.excluded_companies}
            onChange={(e) => handleChange('excluded_companies', e.target.value)}
            placeholder="Companies to exclude from search"
          />
          <Input
            label="Keywords"
            value={preferences.keywords}
            onChange={(e) => handleChange('keywords', e.target.value)}
            placeholder="e.g., React, Python, Machine Learning"
          />

          <Checkbox
            label="Remote Only"
            checked={preferences.remote_only}
            onChange={(e) => handleChange('remote_only', e.target.checked)}
          />

          <div className="space-y-2">
            <label className="text-sm font-medium text-foreground">Job Sources</label>
            <div className="flex flex-wrap gap-2">
              {availableSources.map((source) => (
                <button
                  key={source}
                  onClick={() => toggleSource(source)}
                  className={`px-3 py-1.5 text-sm rounded-lg border transition-colors ${
                    preferences.sources.includes(source)
                      ? 'bg-primary text-primary-foreground border-primary'
                      : 'bg-card text-foreground border-border hover:bg-muted'
                  }`}
                >
                  {source}
                </button>
              ))}
            </div>
          </div>

          <Button onClick={handleSave} disabled={saving}>
            {saving ? 'Saving...' : 'Save Preferences'}
          </Button>
        </CardContent>
      </Card>

      {/* Account */}
      <Card>
        <CardHeader>
          <CardTitle>Account & Data</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div>
            <label className="text-sm font-medium text-foreground">Email</label>
            <p className="text-muted-foreground mt-1">{user?.email || 'Not set'}</p>
          </div>

          <div className="flex flex-wrap gap-3 pt-4 border-t border-border">
            <Button variant="outline" onClick={handleExport}>
              Export My Data
            </Button>
            <Button variant="destructive" onClick={handleDeleteAccount}>
              Delete Account
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Export Modal */}
      <Modal
        open={showExport}
        onClose={() => setShowExport(false)}
        title="Your Data Export"
      >
        <div className="space-y-4">
          <div className="p-4 bg-muted rounded-lg max-h-96 overflow-auto">
            <pre className="text-xs text-foreground whitespace-pre-wrap">
              {exportData}
            </pre>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setShowExport(false)}>
              Close
            </Button>
            <Button
              onClick={() => {
                navigator.clipboard.writeText(exportData);
                toast.success('Copied to clipboard!');
              }}
            >
              Copy
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
