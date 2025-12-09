import { useState } from 'react';
import { Card, CardContent } from '@/components/common/Card';
import { Button } from '@/components/common/Button';
import { Badge } from '@/components/common/Badge';
import { Select } from '@/components/common/Input';
import { useToast } from '@/components/common/Toast';
import { updateApplication, deleteApplication } from '@/services/api';
import { formatDate, getStatusColor } from '@/utils/helpers';

const statusOptions = [
  { value: 'ready', label: 'Ready' },
  { value: 'applied', label: 'Applied' },
  { value: 'interview', label: 'Interview' },
  { value: 'offer', label: 'Offer' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'withdrawn', label: 'Withdrawn' },
];

export function ApplicationCard({ application, onUpdate, onDelete }) {
  const [status, setStatus] = useState(application.status);
  const [updating, setUpdating] = useState(false);
  const toast = useToast();

  const handleStatusChange = async (e) => {
    const newStatus = e.target.value;
    setStatus(newStatus);
    setUpdating(true);

    try {
      await updateApplication(application.id, { status: newStatus });
      toast.success('Status updated');
      onUpdate?.();
    } catch (error) {
      toast.error('Failed to update status');
      setStatus(application.status);
    } finally {
      setUpdating(false);
    }
  };

  const handleDelete = async () => {
    if (!confirm('Delete this application?')) return;

    try {
      await deleteApplication(application.id);
      toast.success('Application deleted');
      onDelete?.();
    } catch (error) {
      toast.error('Failed to delete application');
    }
  };

  return (
    <Card>
      <CardContent className="pt-6">
        <div className="flex items-start justify-between gap-4">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <h3 className="font-semibold text-foreground">
                {application.job_title || 'Job Application'}
              </h3>
              <Badge variant={getStatusColor(application.status)}>
                {application.status}
              </Badge>
            </div>
            {application.company && (
              <p className="text-muted-foreground mt-1">{application.company}</p>
            )}
            <div className="flex flex-wrap items-center gap-4 mt-2 text-sm text-muted-foreground">
              {application.applied_at && (
                <span>Applied: {formatDate(application.applied_at)}</span>
              )}
              {application.job_id && (
                <span>Job ID: {application.job_id}</span>
              )}
            </div>
            {application.notes && (
              <p className="text-sm text-muted-foreground mt-2 p-2 bg-muted rounded">
                {application.notes}
              </p>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 mt-4 pt-4 border-t border-border">
          <Select
            value={status}
            onChange={handleStatusChange}
            options={statusOptions}
            disabled={updating}
            className="w-36"
          />
          <Button
            variant="ghost"
            size="sm"
            onClick={handleDelete}
            className="text-destructive hover:text-destructive"
          >
            Delete
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
