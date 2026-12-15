// UI de deskops sobre plantillas de Astryx. Los datos son las vistas de `deskops view`
// servidas por graph_ui/frontends/desk/serve.py (contrato: deskops/docs/deskops-ui.md).
// Cada pantalla vive en src/screens/ y lee su /api/view/<vista> real; las escrituras
// (advance, ack/promote del inbox) van a serve.py, que las delega a deskops.
import {useMemo, useState} from 'react';
import {Theme} from '@astryxdesign/core/theme';
import {AppShell} from '@astryxdesign/core/AppShell';
import {SideNav, SideNavHeading, SideNavItem, SideNavSection} from '@astryxdesign/core/SideNav';
import {NavIcon} from '@astryxdesign/core/NavIcon';
import {Icon} from '@astryxdesign/core/Icon';
import {VStack} from '@astryxdesign/core/Stack';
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
import {BoardView} from './screens/Board';
import {TareaView} from './screens/Tarea';
import {DrawerView} from './screens/Drawer';
import {InboxView} from './screens/Inbox';
import {FasesView} from './screens/Fases';
import {RevisionView} from './screens/Revision';
import {AgentesView} from './screens/Agentes';

type View = 'board' | 'tarea' | 'drawer' | 'inbox' | 'fases' | 'revision' | 'agentes';

const NAV: {key: View; label: string; icon: typeof Squares2X2Icon}[] = [
  {key: 'board', label: 'Board', icon: Squares2X2Icon},
  {key: 'tarea', label: 'Tarea', icon: DocumentTextIcon},
  {key: 'drawer', label: 'Drawer', icon: ArchiveBoxIcon},
  {key: 'inbox', label: 'Inbox', icon: InboxIcon},
  {key: 'fases', label: 'Fases', icon: ChartBarIcon},
  {key: 'revision', label: 'Revisión', icon: CheckBadgeIcon},
  {key: 'agentes', label: 'Agentes', icon: UserGroupIcon},
];

export function App() {
  const [view, setView] = useState<View>('board');
  const [taskId, setTaskId] = useState<string | null>(null);
  const [mode, setMode] = useState<'light' | 'dark'>('light');
  const page = useMemo(() => {
    const open = (id: string) => {
      setTaskId(id);
      setView('tarea');
    };
    switch (view) {
      case 'board': return <BoardView open={open} />;
      case 'tarea': return <TareaView taskId={taskId} onReview={() => setView('revision')} />;
      case 'drawer': return <DrawerView />;
      case 'inbox': return <InboxView />;
      case 'fases': return <FasesView />;
      case 'revision': return <RevisionView taskId={taskId} />;
      case 'agentes': return <AgentesView open={open} />;
    }
  }, [view, taskId]);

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
                  <SegmentedControl value={mode} onChange={(v: string) => setMode(v as 'light' | 'dark')} label="Tema">
                    <SegmentedControlItem value="light" label="Claro" />
                    <SegmentedControlItem value="dark" label="Oscuro" />
                  </SegmentedControl>
                </VStack>
              </SideNavSection>
            }>
            <SideNavSection title="Desk" isHeaderHidden>
              {NAV.map(item => (
                <SideNavItem
                  key={item.key}
                  label={item.label}
                  icon={item.icon}
                  href="#"
                  isSelected={view === item.key}
                  onClick={(e: {preventDefault?: () => void}) => {
                    e?.preventDefault?.();
                    setView(item.key);
                  }}
                />
              ))}
            </SideNavSection>
          </SideNav>
        }>
        {page}
      </AppShell>
    </Theme>
  );
}
