// src/components/jobs/JobFilters.jsx

import { useState } from 'react';
import { Card, CardContent } from '@/components/common/Card';
import { Input, Checkbox } from '@/components/common/Input';
import { Button } from '@/components/common/Button';

// Fixed options
const JOB_ROLES = [
  { label: 'Any Role', value: '' },
  { label: 'Software Engineer', value: 'Software Engineer' },
  { label: 'Machine Learning Engineer', value: 'Machine Learning Engineer' },
  { label: 'Data Scientist', value: 'Data Scientist' },
  { label: 'DevOps Engineer', value: 'DevOps Engineer' },
];

const LOCATION_OPTIONS = [
  { label: 'Any Location', value: '' },
  { label: 'Remote', value: 'Remote' },
  { label: 'Hyderabad, IND', value: 'Hyderabad, IND' },
  { label: 'Delhi, IND', value: 'Delhi, IND' },
  { label: 'Bengaluru, IND', value: 'Bengaluru, IND' },
  { label: 'Mumbai, IND', value: 'Mumbai, IND' },
  { label: 'Chennai, IND', value: 'Chennai, IND' },
];

const EXPERIENCE_LEVELS = [
  { label: 'Any Experience', value: '' },
  { label: 'Entry Level', value: 'entry' },
  { label: 'Mid Level (2+ Years)', value: 'mid' },
  { label: 'Senior Level (5+ Years)', value: 'senior' },
  { label: 'Executive', value: 'executive' },
];

const MIN_SALARY_OPTIONS = [
  { label: 'Any Minimum Salary', value: '' },
  { label: '50,000+', value: 50000 },
  { label: '75,000+', value: 75000 },
  { label: '100,000+', value: 100000 },
  { label: '150,000+', value: 150000 },
  { label: '200,000+', value: 200000 },
];

const SelectInput = ({ label, value, options, onChange }) => (
  <div className="space-y-1">
    <label className="block text-sm font-medium text-foreground">
      {label}
    </label>
    <select
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="w-full px-3 py-2 border border-input rounded-md bg-background focus:ring-1 focus:ring-primary focus:border-primary text-foreground"
    >
      {options.map((option) => (
        <option key={option.label + String(option.value)} value={option.value}>
          {option.label}
        </option>
      ))}
    </select>
  </div>
);

export function JobFilters({ onSearch, loading }) {
  const [filters, setFilters] = useState({
    roles: '',
    locations: '',
    remoteOnly: false,
    minSalary: '',
    experienceLevel: '',
  });

  const handleChange = (field, value) => {
    setFilters((prev) => ({ ...prev, [field]: value }));
  };

  const handleSubmit = (e) => {
    e.preventDefault();

    const rolesArray = filters.roles ? [filters.roles] : [];
    const locationsArray = filters.locations ? [filters.locations] : [];

    const params = {
      role_titles: rolesArray,
      locations: locationsArray,
      remote_only:
        filters.remoteOnly ||
        (filters.locations && filters.locations.toLowerCase() === 'remote'),
      keywords: [], // no free text keyword input right now
      min_salary:
        filters.minSalary === '' || filters.minSalary == null
          ? null
          : Number(filters.minSalary),
      max_salary: null,
      experience_level: filters.experienceLevel || null,
      sources: [],
      excluded_companies: [],
      limit: 50,
      country: 'us',
    };

    if (typeof onSearch === 'function') {
      onSearch(params);
    }
  };

  return (
    <Card>
      <CardContent className="pt-6">
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            <SelectInput
              label="Role Titles"
              value={filters.roles}
              options={JOB_ROLES}
              onChange={(value) => handleChange('roles', value)}
            />

            <SelectInput
              label="Locations"
              value={filters.locations}
              options={LOCATION_OPTIONS}
              onChange={(value) => handleChange('locations', value)}
            />

            <SelectInput
              label="Min Salary"
              value={filters.minSalary}
              options={MIN_SALARY_OPTIONS}
              onChange={(value) => handleChange('minSalary', value)}
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            <SelectInput
              label="Experience Level"
              value={filters.experienceLevel}
              options={EXPERIENCE_LEVELS}
              onChange={(value) => handleChange('experienceLevel', value)}
            />

            <div className="col-span-1" />

            <div className="pt-6 flex items-end">
              <Checkbox
                label="Remote Only"
                checked={filters.remoteOnly}
                onChange={(e) => handleChange('remoteOnly', e.target.checked)}
              />
            </div>
          </div>

          <div className="flex justify-end">
            <Button type="submit" disabled={loading}>
              {loading ? 'Searching...' : 'Search Jobs'}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

export default JobFilters;
