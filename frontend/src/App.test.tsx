import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { StatusBadge } from './components/ui/DesignSystem';
import MissionsPage from './pages/MissionsPage';
import { MissionProvider } from './context/MissionContext';
import { aetherApi } from './lib/api';

vi.mock('./lib/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./lib/api')>();
  return {
    ...actual,
    aetherApi: {
      ...actual.aetherApi,
      listMissions: vi.fn(),
      getNavICStatus: vi.fn(),
      createMission: vi.fn(),
    },
  };
});

describe('AETHER UI Components & Accessibility', () => {
  beforeEach(() => {
    vi.mocked(aetherApi.listMissions).mockResolvedValue([
      {
        id: 'mis_demo_flood_india',
        code: 'MIS-IND-DEMO-001',
        title: 'DEMO FLOOD RESPONSE — INDIA',
        disaster_type: 'flood',
        description: 'Demo flood scenario',
        location_name: 'Assam, India',
        latitude: 26.1855,
        longitude: 91.7458,
        coordinate_source: 'demo',
        priority: 'critical',
        status: 'active',
        started_at: '2026-12-01T00:00:00Z',
        is_demo: true,
        created_at: '2026-12-01T00:00:00Z',
        updated_at: '2026-12-01T00:00:00Z',
      },
    ]);
    vi.mocked(aetherApi.getNavICStatus).mockResolvedValue({
      designated_constellation: 'NavIC / IRNSS (ISRO)',
      reference_url: 'https://www.isro.gov.in/ISRO_EN/SatelliteNavigationServices.html',
      browser_geolocation_enabled: false,
      hardware_serial_ports: [],
      receivers: [],
    });
  });

  it('renders accessible severity badges with explicit text labels (not color alone)', () => {
    render(<StatusBadge value="critical" />);
    expect(screen.getByText('CRITICAL')).toBeInTheDocument();
  });

  it('validates Mission creation inputs client-side before submission', async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <MissionProvider>
          <MissionsPage />
        </MissionProvider>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText(/DEMO FLOOD RESPONSE — INDIA/i)).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /Create Mission/i }));
    expect(await screen.findByText(/Title must be at least 3 characters/i)).toBeInTheDocument();
    expect(await screen.findByText(/Location name is required/i)).toBeInTheDocument();
    expect(aetherApi.createMission).not.toHaveBeenCalled();
  });
});
