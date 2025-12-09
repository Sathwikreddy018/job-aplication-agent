import { useState, useEffect } from 'react';
import { ApplicationCard } from '@/components/applications/ApplicationCard';
import { ApplicationStats } from '@/components/applications/ApplicationStats';
import { CreateApplication } from '@/components/applications/CreateApplication';
import { Loading } from '@/components/common/Loading';
import { useToast } from '@/components/common/Toast';
import { listApplications } from '@/services/api';

export function Applications() {
  const [applications, setApplications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshTrigger, setRefreshTrigger] = useState(0);
  const toast = useToast();

  useEffect(() => {
    loadApplications();
  }, [refreshTrigger]);

  const loadApplications = async () => {
    try {
      const data = await listApplications();
      setApplications(data.applications || data || []);
    } catch (error) {
      toast.error('Failed to load applications');
    } finally {
      setLoading(false);
    }
  };

  const handleRefresh = () => {
    setRefreshTrigger((prev) => prev + 1);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-foreground">Applications</h1>
        <p className="text-muted-foreground mt-1">
          Track and manage your job applications
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Main Content */}
        <div className="lg:col-span-2 space-y-6">
          <CreateApplication onSuccess={handleRefresh} />

          {loading ? (
            <div className="flex items-center justify-center py-12">
              <Loading text="Loading applications..." />
            </div>
          ) : applications.length === 0 ? (
            <div className="text-center py-12">
              <svg
                xmlns="http://www.w3.org/2000/svg"
                width="48"
                height="48"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.5"
                className="mx-auto text-muted-foreground mb-4"
              >
                <path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2" />
                <path d="M15 2H9a1 1 0 0 0-1 1v2a1 1 0 0 0 1 1h6a1 1 0 0 0 1-1V3a1 1 0 0 0-1-1Z" />
              </svg>
              <h3 className="text-lg font-medium text-foreground mb-1">
                No applications yet
              </h3>
              <p className="text-sm text-muted-foreground">
                Start tracking your applications using the form above
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              <p className="text-sm text-muted-foreground">
                {applications.length} application{applications.length !== 1 ? 's' : ''}
              </p>
              {applications.map((app) => (
                <ApplicationCard
                  key={app.id}
                  application={app}
                  onUpdate={handleRefresh}
                  onDelete={handleRefresh}
                />
              ))}
            </div>
          )}
        </div>

        {/* Sidebar */}
        <div>
          <ApplicationStats refreshTrigger={refreshTrigger} />
        </div>
      </div>
    </div>
  );
}
