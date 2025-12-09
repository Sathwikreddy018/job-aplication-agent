import { useState, useEffect } from 'react';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/common/Card';
import { Loading } from '@/components/common/Loading';
import { useToast } from '@/components/common/Toast';
import { getApplicationStats } from '@/services/api';
import { classNames } from '@/utils/helpers';

const statusConfig = {
  ready: { label: 'Ready', color: 'bg-secondary' },
  applied: { label: 'Applied', color: 'bg-primary' },
  interview: { label: 'Interview', color: 'bg-warning' },
  offer: { label: 'Offer', color: 'bg-success' },
  rejected: { label: 'Rejected', color: 'bg-destructive' },
  withdrawn: { label: 'Withdrawn', color: 'bg-muted' },
};

export function ApplicationStats({ refreshTrigger }) {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const toast = useToast();

  useEffect(() => {
    loadStats();
  }, [refreshTrigger]);

  const loadStats = async () => {
    try {
      const data = await getApplicationStats();
      setStats(data);
    } catch (error) {
      // Stats might not be available, that's okay
      console.log('Stats not available');
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <Card>
        <CardContent className="py-8">
          <Loading text="Loading stats..." />
        </CardContent>
      </Card>
    );
  }

  const total = stats?.total || 0;
  const byStatus = stats?.by_status || {};

  return (
    <Card>
      <CardHeader>
        <CardTitle>Application Stats</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="text-center mb-6">
          <div className="text-4xl font-bold text-primary">{total}</div>
          <p className="text-sm text-muted-foreground">Total Applications</p>
        </div>

        {/* Status bars */}
        <div className="space-y-3">
          {Object.entries(statusConfig).map(([key, config]) => {
            const count = byStatus[key] || 0;
            const percentage = total > 0 ? (count / total) * 100 : 0;

            return (
              <div key={key} className="space-y-1">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-muted-foreground">{config.label}</span>
                  <span className="font-medium text-foreground">{count}</span>
                </div>
                <div className="h-2 bg-muted rounded-full overflow-hidden">
                  <div
                    className={classNames('h-full rounded-full transition-all duration-500', config.color)}
                    style={{ width: `${percentage}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      </CardContent>
    </Card>
  );
}
