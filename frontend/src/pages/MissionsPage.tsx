import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Plus } from 'lucide-react';
import { aetherApi, extractApiError, type Mission } from '../lib/api';
import { useMissionContext } from '../context/missionContextState';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
} from '../components/ui/DesignSystem';

const missionSchema = z.object({
  title: z.string().min(3, 'Title must be at least 3 characters'),
  disaster_type: z.enum(['flood', 'earthquake', 'cyclone', 'landslide', 'wildfire', 'other']),
  location_name: z.string().min(2, 'Location name is required'),
  description: z.string().max(1000).optional(),
  latitude: z
    .string()
    .optional()
    .refine((v) => !v || (!Number.isNaN(Number(v)) && Number(v) >= -90 && Number(v) <= 90), {
      message: 'Latitude must be between -90 and 90',
    }),
  longitude: z
    .string()
    .optional()
    .refine((v) => !v || (!Number.isNaN(Number(v)) && Number(v) >= -180 && Number(v) <= 180), {
      message: 'Longitude must be between -180 and 180',
    }),
  priority: z.enum(['critical', 'high', 'medium', 'low']),
});

type MissionFormValues = z.infer<typeof missionSchema>;

export default function MissionsPage() {
  const {
    missions,
    selectedMissionId,
    setSelectedMissionId,
    refreshContext,
    loading,
    setBannerMessage,
  } = useMissionContext();
  const [submitError, setSubmitError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<MissionFormValues>({
    resolver: zodResolver(missionSchema),
    defaultValues: {
      disaster_type: 'flood',
      priority: 'high',
    },
  });

  const onSubmit = async (values: MissionFormValues) => {
    setSubmitError(null);
    try {
      const created = await aetherApi.createMission({
        title: values.title,
        disaster_type: values.disaster_type,
        location_name: values.location_name,
        description: values.description || '',
        latitude: values.latitude ? Number(values.latitude) : null,
        longitude: values.longitude ? Number(values.longitude) : null,
        coordinate_source: 'manual',
        priority: values.priority,
      });
      setSelectedMissionId(created.id);
      setBannerMessage(`Mission "${created.title}" created (${created.code}).`);
      reset();
      await refreshContext();
    } catch (err) {
      setSubmitError(extractApiError(err));
    }
  };

  const handleStatusChange = async (mission: Mission, nextStatus: Mission['status']) => {
    setSubmitError(null);
    try {
      await aetherApi.updateMission(mission.id, { status: nextStatus });
      setBannerMessage(`Mission "${mission.title}" status updated to ${nextStatus}.`);
      await refreshContext();
    } catch (err) {
      setSubmitError(extractApiError(err));
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Mission Management</h1>
        <p className="text-sm text-slate-400">
          Create disaster response missions with manual coordinates (never browser GPS) and track
          status.
        </p>
      </div>

      {submitError && <ErrorBanner message={submitError} />}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Create New Mission" subtitle="Manual coordinates labelled MANUAL">
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-3" noValidate>
            <div>
              <label htmlFor="mis-title" className="mb-1 block text-xs font-medium text-slate-300">
                Mission Title
              </label>
              <input
                id="mis-title"
                {...register('title')}
                placeholder="e.g. Brahmaputra Sector 4 Assessment"
                className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
              />
              {errors.title && <p className="mt-1 text-xs text-rose-400">{errors.title.message}</p>}
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="mis-type" className="mb-1 block text-xs font-medium text-slate-300">
                  Disaster Type
                </label>
                <select
                  id="mis-type"
                  {...register('disaster_type')}
                  className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
                >
                  <option value="flood">Flood</option>
                  <option value="earthquake">Earthquake</option>
                  <option value="cyclone">Cyclone</option>
                  <option value="landslide">Landslide</option>
                  <option value="wildfire">Wildfire</option>
                  <option value="other">Other</option>
                </select>
              </div>
              <div>
                <label htmlFor="mis-prio" className="mb-1 block text-xs font-medium text-slate-300">
                  Priority
                </label>
                <select
                  id="mis-prio"
                  {...register('priority')}
                  className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
                >
                  <option value="critical">Critical</option>
                  <option value="high">High</option>
                  <option value="medium">Medium</option>
                  <option value="low">Low</option>
                </select>
              </div>
            </div>

            <div>
              <label htmlFor="mis-loc" className="mb-1 block text-xs font-medium text-slate-300">
                Location Name
              </label>
              <input
                id="mis-loc"
                {...register('location_name')}
                placeholder="City / District / State"
                className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
              />
              {errors.location_name && (
                <p className="mt-1 text-xs text-rose-400">{errors.location_name.message}</p>
              )}
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="mis-lat" className="mb-1 block text-xs font-medium text-slate-300">
                  Manual Latitude
                </label>
                <input
                  id="mis-lat"
                  {...register('latitude')}
                  placeholder="26.1855"
                  className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
                />
                {errors.latitude && (
                  <p className="mt-1 text-xs text-rose-400">{errors.latitude.message}</p>
                )}
              </div>
              <div>
                <label htmlFor="mis-lon" className="mb-1 block text-xs font-medium text-slate-300">
                  Manual Longitude
                </label>
                <input
                  id="mis-lon"
                  {...register('longitude')}
                  placeholder="91.7458"
                  className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
                />
                {errors.longitude && (
                  <p className="mt-1 text-xs text-rose-400">{errors.longitude.message}</p>
                )}
              </div>
            </div>

            <div>
              <label htmlFor="mis-desc" className="mb-1 block text-xs font-medium text-slate-300">
                Description
              </label>
              <textarea
                id="mis-desc"
                rows={3}
                {...register('description')}
                className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
              />
            </div>

            <Button type="submit" loading={isSubmitting} className="w-full">
              <Plus className="h-4 w-4" aria-hidden="true" />
              <span>Create Mission</span>
            </Button>
          </form>
        </Card>

        <Card
          title="Mission History & Status"
          subtitle="Single source of truth across all modules"
          className="lg:col-span-2"
        >
          {loading ? (
            <LoadingState />
          ) : missions.length === 0 ? (
            <EmptyState
              title="No missions"
              description="Create a mission or reset the demo dataset."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
                  <tr>
                    <th scope="col" className="py-2 pr-3">
                      Code / Title
                    </th>
                    <th scope="col" className="py-2 pr-3">
                      Type
                    </th>
                    <th scope="col" className="py-2 pr-3">
                      Priority
                    </th>
                    <th scope="col" className="py-2 pr-3">
                      Source
                    </th>
                    <th scope="col" className="py-2">
                      Status
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {missions.map((m) => (
                    <tr key={m.id} className={m.id === selectedMissionId ? 'bg-amber-500/5' : ''}>
                      <td className="py-3 pr-3">
                        <button
                          type="button"
                          onClick={() => setSelectedMissionId(m.id)}
                          className="text-left font-medium text-white hover:text-amber-300"
                        >
                          {m.title}
                        </button>
                        <div className="text-xs text-slate-400">
                          {m.code} · {m.location_name}
                        </div>
                      </td>
                      <td className="py-3 pr-3 uppercase text-xs text-slate-300">
                        {m.disaster_type}
                      </td>
                      <td className="py-3 pr-3">
                        <StatusBadge value={m.priority} />
                      </td>
                      <td className="py-3 pr-3">
                        <StatusBadge value={m.is_demo ? 'demo' : m.coordinate_source} />
                      </td>
                      <td className="py-3">
                        <select
                          aria-label={`Status for ${m.title}`}
                          value={m.status}
                          onChange={(e) =>
                            void handleStatusChange(m, e.target.value as Mission['status'])
                          }
                          className="rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs text-white"
                        >
                          <option value="active">Active</option>
                          <option value="monitoring">Monitoring</option>
                          <option value="resolved">Resolved</option>
                          <option value="archived">Archived</option>
                        </select>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
