// UI de deskops sobre plantillas de Astryx. Los datos son las vistas de `deskops view`
// servidas por graph_ui/frontends/desk/serve.py (contrato: deskops/docs/deskops-ui.md).
// Cada pantalla vive en src/screens/ y lee su /api/view/<vista> real; las escrituras
// (advance, ack/promote del inbox) van a serve.py, que las delega a deskops.
// El shell (selector de desks, refresco manual, contadores, enlaces externos) sigue al
// shell vanilla retirado: GET /api/desks y ?desk=, GET /api/config, botón Actualizar.
import {useEffect, useMemo, useState} from 'react';
import {Theme} from '@astryxdesign/core/theme';
import {AppShell} from '@astryxdesign/core/AppShell';
import {SideNav, SideNavHeading, SideNavItem, SideNavSection} from '@astryxdesign/core/SideNav';
import {NavIcon} from '@astryxdesign/core/NavIcon';
import {Icon} from '@astryxdesign/core/Icon';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Text} from '@astryxdesign/core/Text';
import {Button} from '@astryxdesign/core/Button';
import {Selector} from '@astryxdesign/core/Selector';
import {SegmentedControl, SegmentedControlItem} from '@astryxdesign/core/SegmentedControl';
import {
  Squares2X2Icon,
  DocumentTextIcon,
  ArchiveBoxIcon,
  InboxIcon,
  ChartBarIcon,
  CheckBadgeIcon,
  RectangleStackIcon,
  UserGroupIcon,
} from '@heroicons/react/24/outline';
import {themes, defaultThemeSlug} from './astryx-themes';
import {useApi, useView, type Agents, type Board, type Desks, type UiConfig} from './api';
import {navCounts, viewSuffix} from './actions';
import {BoardView} from './screens/Board';
import {TareaView} from './screens/Tarea';
import {DrawerView} from './screens/Drawer';
import {InboxView} from './screens/Inbox';
import {FasesView} from './screens/Fases';
import {RevisionView} from './screens/Revision';
import {AgentesView} from './screens/Agentes';

type View = 'board' | 'tarea' | 'drawer' | 'inbox' | 'fases' | 'revision' | 'agentes';

const NAV: {key: View; label: string; icon: typeof Squares2X2Icon; count?: keyof ReturnType<typeof navCounts>}[] = [
  {key: 'board', label: 'Board', icon: Squares2X2Icon, count: 'tasks'},
  {key: 'tarea', label: 'Tarea', icon: DocumentTextIcon},
  {key: 'drawer', label: 'Drawer', icon: ArchiveBoxIcon, count: 'drawer'},
  {key: 'inbox', label: 'Inbox', icon: InboxIcon, count: 'inbox'},
  {key: 'fases', label: 'Fases', icon: ChartBarIcon},
  {key: 'revision', label: 'Revisión', icon: CheckBadgeIcon},
  {key: 'agentes', label: 'Agentes', icon: UserGroupIcon, count: 'workers'},
];

/** Desk inicial: el `?desk=` de la URL (como el vanilla), o '' hasta que /api/desks diga el default. */
function initialDesk(): string {
  return new URLSearchParams(location.search).get('desk') || '';
}

export function App() {
  const [view, setView] = useState<View>('board');
  const [taskId, setTaskId] = useState<string | null>(null);
  const [mode, setMode] = useState<'light' | 'dark'>('light');
  const [desk, setDesk] = useState(initialDesk);
  const [refreshKey, setRefreshKey] = useState(0);

  const desks = useApi<Desks>('/api/desks');
  const config = useApi<UiConfig>('/api/config');
  useEffect(() => {
    if (!desk && desks.data?.default) setDesk(desks.data.default);
  }, [desk, desks.data]);

  const board = useView<Board>(viewSuffix('board', {desk, refresh: refreshKey}));
  const drawer = useView<{count: number}>(viewSuffix('drawer', {desk, refresh: refreshKey}));
  const inbox = useView<{open: number}>(viewSuffix('inbox', {desk, refresh: refreshKey}));
  const agents = useView<Agents>(viewSuffix('agents', {desk, refresh: refreshKey}));
  const counts = navCounts({board: board.data, drawer: drawer.data, inbox: inbox.data, agents: agents.data});

  const chooseDesk = (id: string) => {
    setDesk(id);
    const search = new URLSearchParams(location.search);
    search.set('desk', id);
    history.replaceState(null, '', `${location.pathname}?${search.toString()}${location.hash}`);
  };
  const refresh = () => setRefreshKey(n => n + 1);
  const currentDeskPath = desks.data?.desks.find(d => d.id === desk)?.path ?? '';

  const page = useMemo(() => {
    const open = (id: string) => {
      setTaskId(id);
      setView('tarea');
    };
    const common = {desk: desk || undefined, refreshKey, config: config.data};
    switch (view) {
      case 'board': return <BoardView open={open} {...common} onWritten={refresh} />;
      case 'tarea': return <TareaView taskId={taskId} onReview={() => setView('revision')} open={open} {...common} onWritten={refresh} />;
      case 'drawer': return <DrawerView {...common} />;
      case 'inbox': return <InboxView {...common} onWritten={refresh} />;
      case 'fases': return <FasesView {...common} />;
      case 'revision': return <RevisionView taskId={taskId} {...common} />;
      case 'agentes': return <AgentesView open={open} {...common} />;
    }
  }, [view, taskId, desk, refreshKey, config.data]);

  return (
    <Theme theme={themes[defaultThemeSlug]} mode={mode}>
      <AppShell
        contentPadding={0}
        sideNav={
          <SideNav
            collapsible
            resizable={{defaultWidth: 240, minWidth: 200, maxWidth: 360}}
            header={<SideNavHeading heading="deskops" icon={<NavIcon icon={<Icon icon={RectangleStackIcon} size="sm" />} />} headingHref="#" />}
            footer={
              <SideNavSection title="Ajustes" isHeaderHidden>
                <VStack gap={2} padding={2}>
                  <Selector
                    label="Desk activo"
                    options={(desks.data?.desks ?? []).map(d => d.id)}
                    value={desk || undefined}
                    placeholder="Desk…"
                    onChange={chooseDesk}
                  />
                  {currentDeskPath && (
                    <Text size="sm" color="secondary" style={{fontFamily: 'monospace', wordBreak: 'break-all'}}>{currentDeskPath}</Text>
                  )}
                  <HStack gap={2}>
                    <Button label="Actualizar" variant="secondary" size="sm" onClick={refresh} />
                  </HStack>
                  <SegmentedControl value={mode} onChange={(v: string) => setMode(v as 'light' | 'dark')} label="Tema">
                    <SegmentedControlItem value="light" label="Claro" />
                    <SegmentedControlItem value="dark" label="Oscuro" />
                  </SegmentedControl>
                </VStack>
              </SideNavSection>
            }>
            <SideNavSection title="Desk" isHeaderHidden>
              {NAV.map(item => {
                const count = item.count ? counts[item.count] : '';
                return (
                  <SideNavItem
                    key={item.key}
                    label={count ? `${item.label} (${count})` : item.label}
                    icon={item.icon}
                    href="#"
                    isSelected={view === item.key}
                    onClick={(e: {preventDefault?: () => void}) => {
                      e?.preventDefault?.();
                      setView(item.key);
                    }}
                  />
                );
              })}
            </SideNavSection>
          </SideNav>
        }>
        {page}
      </AppShell>
    </Theme>
  );
}
