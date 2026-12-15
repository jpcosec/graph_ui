// UI de deskops sobre plantillas de Astryx. Los datos son las vistas de `deskops view`
// servidas por graph_ui/frontends/desk/serve.py (contrato: deskops/docs/deskops-ui.md).
// Solo lectura por ahora: los botones que escriben se muestran deshabilitados.
import {useMemo, useState, type ReactNode} from 'react';
import {Theme} from '@astryxdesign/core/theme';
import {AppShell} from '@astryxdesign/core/AppShell';
import {SideNav, SideNavHeading, SideNavItem, SideNavSection} from '@astryxdesign/core/SideNav';
import {NavIcon} from '@astryxdesign/core/NavIcon';
import {Icon} from '@astryxdesign/core/Icon';
import {Divider} from '@astryxdesign/core/Divider';
import {Layout, LayoutContent, LayoutHeader} from '@astryxdesign/core/Layout';
import {Card} from '@astryxdesign/core/Card';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {Button} from '@astryxdesign/core/Button';
import {SegmentedControl, SegmentedControlItem} from '@astryxdesign/core/SegmentedControl';
import {
  Squares2X2Icon,
  DocumentTextIcon,
  ArchiveBoxIcon,
  InboxIcon,
  ChartBarIcon,
  CheckBadgeIcon,
  RectangleStackIcon,
} from '@heroicons/react/24/outline';
import {themes, defaultThemeSlug} from './astryx-themes';
import {useView, type Board, type Card as TaskCard, type DrawerItem, type Note, type TaskDetail} from './api';
import {filterCards, tagOptions} from './filter';

type View = 'board' | 'tarea' | 'drawer' | 'inbox' | 'fases' | 'revision';

function Slot({width = '100%', height = 16}: {width?: number | string; height?: number}) {
  return <Card variant="muted" padding={0} width={width} height={height} />;
}

function Page({title, hint, actions, children}: {title: string; hint: string; actions?: ReactNode; children: ReactNode}) {
  return (
    <Layout
      height="fill"
      header={
        <LayoutHeader hasDivider padding={4}>
          <HStack gap={3} vAlign="center">
            <VStack gap={1}>
              <Heading level={2}>{title}</Heading>
              <Text color="secondary">{hint}</Text>
            </VStack>
            <span style={{flex: 1}} />
            {actions}
          </HStack>
        </LayoutHeader>
      }
      content={<LayoutContent padding={5}>{children}</LayoutContent>}
    />
  );
}

/** Carga, error o contenido, con los huecos grises mientras llega el dato. */
function Loading<T>({state, children}: {state: {data?: T; error?: string; loading: boolean}; children: (data: T) => ReactNode}) {
  if (state.error) return <Card padding={4}><Text color="secondary">No se pudo leer la vista: {state.error}</Text></Card>;
  if (state.loading || !state.data) {
    return (
      <VStack gap={2}>
        <Slot width="60%" height={20} />
        <Slot />
        <Slot width="80%" />
      </VStack>
    );
  }
  return <>{children(state.data)}</>;
}

const NODE_LABEL: Record<string, string> = {
  'ritual-execution': 'Ejecución',
  'ritual-testing': 'Pruebas',
  'ritual-closeout': 'Cierre',
};

function FilterBar({cards, active, setActive}: {cards: TaskCard[]; active: string[]; setActive: (tags: string[]) => void}) {
  const toggle = (tag: string) => setActive(active.includes(tag) ? active.filter(t => t !== tag) : [...active, tag]);
  return (
    <Card padding={3}>
      <HStack gap={2} vAlign="center" wrap="wrap">
        <Text weight="semibold">Filtrar por tags, owner o host</Text>
        {tagOptions(cards).map(tag => (
          <Button key={tag} size="sm" label={tag} variant={active.includes(tag) ? 'primary' : 'secondary'} onClick={() => toggle(tag)} />
        ))}
        <span style={{flex: 1}} />
        {active.length > 0 && <Button size="sm" label="Limpiar" variant="secondary" onClick={() => setActive([])} />}
      </HStack>
    </Card>
  );
}

function BoardView({open}: {open: (id: string) => void}) {
  const state = useView<Board>('board');
  const [active, setActive] = useState<string[]>([]);
  return (
    <Page title="Board" hint="Kanban Board · una columna por nodo del ciclo de vida" actions={<Button label="Nueva tarea" isDisabled />}>
      <Loading state={state}>
        {board => {
          const cards = board.columns.flatMap(column => column.tasks);
          const visible = (card: TaskCard) => filterCards([card], active).length > 0;
          return (
            <VStack gap={4}>
              <HStack gap={3}>
                <Badge label={`${board.counts.tasks} tareas`} variant="neutral" />
                <Badge label={`compuertas ${board.counts.gates_holding}/${board.counts.gates_total}`} variant="neutral" />
                {board.errors.length > 0 && <Badge label={`${board.errors.length} errores`} variant="error" />}
              </HStack>
              <FilterBar cards={cards} active={active} setActive={setActive} />
              <HStack gap={4} vAlign="start">
                {board.columns.map(column => (
                  <VStack key={column.node} gap={3} width={320}>
                    <HStack gap={2} vAlign="center">
                      <Text weight="semibold">{NODE_LABEL[column.node] ?? column.node}</Text>
                      <Badge label={String(column.count)} variant="neutral" />
                    </HStack>
                    {column.tasks.filter(visible).map(card => (
                      <TaskCardView key={card.id} card={card} onOpen={() => open(card.id)} />
                    ))}
                  </VStack>
                ))}
              </HStack>
            </VStack>
          );
        }}
      </Loading>
    </Page>
  );
}

function TaskCardView({card, onOpen}: {card: TaskCard; onOpen: () => void}) {
  const tags = card.tags ?? [];
  const owner = card.owner ?? tags.find(tag => tag.startsWith('owner:'))?.slice('owner:'.length);
  const host = card.host ?? tags.find(tag => tag.startsWith('host:'))?.slice('host:'.length);
  return (
    <Card padding={3}>
      <VStack gap={2}>
        <Text weight="semibold">{card.title}</Text>
        <HStack gap={2} wrap="wrap">
          <Badge label={card.task_type} variant="neutral" />
          <Badge label={card.status} variant="neutral" />
          <Badge label={`compuerta ${card.gates_holding}/${card.gates_total}`} variant={card.gates_holding > 0 ? 'success' : 'warning'} />
          {owner && <Badge label={`owner:${owner}`} variant="neutral" />}
          {host && <Badge label={`host:${host}`} variant="neutral" />}
          {tags.filter(tag => !tag.startsWith('owner:') && !tag.startsWith('host:')).map(tag => (
            <Badge key={tag} label={tag} variant="neutral" />
          ))}
        </HStack>
        <HStack gap={2}>
          <span style={{flex: 1}} />
          <Button size="sm" label="Abrir" variant="secondary" onClick={onOpen} />
        </HStack>
      </VStack>
    </Card>
  );
}

function Section({title, children}: {title: string; children: ReactNode}) {
  return (
    <VStack gap={2}>
      <Text weight="semibold">{title}</Text>
      {children}
    </VStack>
  );
}

function Prose({text}: {text?: string}) {
  return text ? <Text style={{whiteSpace: 'pre-wrap'}}>{text}</Text> : <Text color="secondary">—</Text>;
}

function List({items}: {items: string[]}) {
  if (items.length === 0) return <Text color="secondary">—</Text>;
  return (
    <VStack gap={1}>
      {items.map(item => (
        <Text key={item} size="sm" style={{fontFamily: 'monospace', wordBreak: 'break-all'}}>{item}</Text>
      ))}
    </VStack>
  );
}

function TareaView({taskId}: {taskId: string | null}) {
  const state = useView<{task: TaskDetail}>(taskId ? `task?id=${encodeURIComponent(taskId)}` : null);
  if (!taskId) {
    return (
      <Page title="Tarea" hint="Work Item Detail · elige una tarea en el Board">
        <Text color="secondary">Ninguna tarea seleccionada.</Text>
      </Page>
    );
  }
  return (
    <Page
      title="Tarea"
      hint="Work Item Detail · TaskDoc con su compuerta, evidencia declarada y recibos"
      actions={
        <HStack gap={2}>
          <Button label="Revisar" variant="secondary" isDisabled />
          <Button label="Avanzar" isDisabled />
        </HStack>
      }>
      <Loading state={state}>
        {({task}) => (
          <HStack gap={5} vAlign="start">
            <VStack gap={5} width="66%">
              <VStack gap={1}>
                <Heading level={3}>{task.title}</Heading>
                <Text color="secondary" size="sm" style={{fontFamily: 'monospace'}}>{task.id}</Text>
              </VStack>
              <Section title="Why"><Prose text={task.why} /></Section>
              <Section title="Goal"><Prose text={task.goal} /></Section>
              <Section title="Scope"><Prose text={task.scope} /></Section>
              <Section title="Implementation Path"><Prose text={task.implementation_path} /></Section>
              <Section title="Validation"><List items={task.validation} /></Section>
              <Section title="Done When"><Prose text={task.done_when} /></Section>
              <Divider />
              <Section title="Historial del ciclo"><List items={task.history} /></Section>
            </VStack>
            <VStack gap={4} width="34%">
              <Section title="Nodo actual"><Text>{NODE_LABEL[task.current_node] ?? task.current_node} · {task.status}</Text></Section>
              <Section title="Tipo"><Text>{task.task_type}</Text></Section>
              <Section title="Responsable y tags"><List items={task.tags ?? []} /></Section>
              <Section title="Depende de"><List items={task.depends_on} /></Section>
              <Section title="Evidencia declarada">
                <HStack gap={2} wrap="wrap">
                  {task.closeout.evidence.map(item => (
                    <Badge key={item.gate} label={`${item.gate}: ${item.state}`} variant={item.state === 'holds' ? 'success' : item.state === 'failing' ? 'error' : 'neutral'} />
                  ))}
                </HStack>
              </Section>
              <Card padding={3}>
                <VStack gap={2}>
                  <Text weight="semibold">Compuerta siguiente</Text>
                  {task.gates.map(gate => (
                    <VStack key={gate.relation_type} gap={1}>
                      <HStack gap={2}>
                        <Badge label={gate.holds ? 'se cumple' : 'retenida'} variant={gate.holds ? 'success' : 'warning'} />
                        <Text size="sm">{gate.relation_type} → {NODE_LABEL[gate.target] ?? gate.target}</Text>
                      </HStack>
                      {(gate.findings ?? []).map(finding => (
                        <Text key={finding.code} size="sm" color="secondary">{finding.code}</Text>
                      ))}
                    </VStack>
                  ))}
                </VStack>
              </Card>
              <Section title="Pills"><List items={task.pills.map(p => p.title)} /></Section>
              <Section title="Archivos"><List items={task.files} /></Section>
            </VStack>
          </HStack>
        )}
      </Loading>
    </Page>
  );
}

function titleOf(item: DrawerItem): string {
  const heading = item.markdown.split('\n').find(line => line.startsWith('# '));
  return heading ? heading.slice(2) : item.id;
}

function DrawerView() {
  const state = useView<{tasks: DrawerItem[]; count: number}>('drawer');
  const [selected, setSelected] = useState<string | null>(null);
  return (
    <Page title="Drawer" hint="Tree Table · trabajo diferido; una tarea se escribe con deskops add task --from-drawer">
      <Loading state={state}>
        {drawer => {
          const item = drawer.tasks.find(t => t.id === selected);
          return (
            <HStack gap={5} vAlign="start">
              <VStack gap={1} width="50%">
                <Badge label={`${drawer.count} elementos`} variant="neutral" />
                {drawer.tasks.map(t => (
                  <Button key={t.id} label={titleOf(t)} variant={t.id === selected ? 'primary' : 'secondary'} onClick={() => setSelected(t.id)} />
                ))}
              </VStack>
              <Card padding={4} width="50%">
                {item ? <Prose text={item.markdown.replace(/^---[\s\S]*?---\n/, '')} /> : <Text color="secondary">Elige un elemento.</Text>}
              </Card>
            </HStack>
          );
        }}
      </Loading>
    </Page>
  );
}

function InboxView() {
  const state = useView<{notes: Note[]; count: number; open: number}>('inbox');
  const [onlyOpen, setOnlyOpen] = useState(true);
  const [selected, setSelected] = useState<string | null>(null);
  return (
    <Page
      title="Inbox"
      hint="Inbox Table · notas entrantes de otros repos"
      actions={
        <SegmentedControl value={onlyOpen ? 'open' : 'all'} onChange={(v: string) => setOnlyOpen(v === 'open')} label="Notas">
          <SegmentedControlItem value="open" label="Abiertas" />
          <SegmentedControlItem value="all" label="Todas" />
        </SegmentedControl>
      }>
      <Loading state={state}>
        {inbox => {
          const notes = inbox.notes.filter(n => !onlyOpen || !n.acknowledged);
          const note = inbox.notes.find(n => n.id === selected);
          return (
            <HStack gap={5} vAlign="start">
              <VStack gap={2} width="40%">
                <Text color="secondary">{inbox.open} abiertas de {inbox.count}</Text>
                {notes.map(n => (
                  <Card key={n.id} padding={3}>
                    <VStack gap={1}>
                      <HStack gap={2}>
                        <Badge label={n.kind} variant="neutral" />
                        <Text size="sm" color="secondary">{n.sender} · {n.date.slice(0, 10)}</Text>
                      </HStack>
                      <Text weight="semibold">{n.title}</Text>
                      <HStack gap={2}>
                        <span style={{flex: 1}} />
                        <Button size="sm" label="Leer" variant="secondary" onClick={() => setSelected(n.id)} />
                      </HStack>
                    </VStack>
                  </Card>
                ))}
              </VStack>
              <Card padding={4} width="60%">
                {note ? (
                  <VStack gap={3}>
                    <Heading level={3}>{note.title}</Heading>
                    <Text color="secondary" size="sm">{note.sender} → {note.kind} · {note.status}</Text>
                    <Divider />
                    <Prose text={note.body} />
                    <HStack gap={2}>
                      <Button label="Convertir en tarea" isDisabled />
                      <Button label="Ack" variant="secondary" isDisabled />
                    </HStack>
                  </VStack>
                ) : (
                  <Text color="secondary">Elige una nota.</Text>
                )}
              </Card>
            </HStack>
          );
        }}
      </Loading>
    </Page>
  );
}

function FasesView() {
  const state = useView<Board>('board');
  return (
    <Page title="Fases" hint="Project Status Dashboard · avance del Board y de sus fases">
      <Loading state={state}>
        {board => (
          <VStack gap={5}>
            <HStack gap={4}>
              {[
                ['Tareas en el Board', board.counts.tasks],
                ['Compuertas que se cumplen', `${board.counts.gates_holding}/${board.counts.gates_total}`],
                ['Fases declaradas', board.phases.length],
                ['Errores de la vista', board.errors.length],
              ].map(([label, value]) => (
                <Card key={String(label)} padding={4} width="25%">
                  <VStack gap={2}>
                    <Text color="secondary" size="sm">{label}</Text>
                    <Heading level={2}>{String(value)}</Heading>
                  </VStack>
                </Card>
              ))}
            </HStack>
            {board.phases.length === 0 ? (
              <Card padding={4}><Text color="secondary">El Board no declara fases.</Text></Card>
            ) : (
              board.phases.map(phase => (
                <Card key={phase.id} padding={4}>
                  <VStack gap={2}>
                    <HStack gap={2}>
                      <Text weight="semibold">{phase.id}</Text>
                      <Badge label={phase.complete ? 'completa' : 'abierta'} variant={phase.complete ? 'success' : 'neutral'} />
                    </HStack>
                    <List items={phase.tasks.map(t => `${t.complete ? '✓' : '·'} ${t.title}`)} />
                  </VStack>
                </Card>
              ))
            )}
            <Card padding={4}>
              <VStack gap={2}>
                <Text weight="semibold">DAG de dependencias (la vista de grafo de graph_ui va aquí)</Text>
                <Slot height={160} />
              </VStack>
            </Card>
          </VStack>
        )}
      </Loading>
    </Page>
  );
}

function RevisionView({taskId}: {taskId: string | null}) {
  const state = useView<{task: TaskDetail}>(taskId ? `task?id=${encodeURIComponent(taskId)}` : null);
  return (
    <Page title="Revisión" hint="Recibos de revisión de la tarea seleccionada (ReviewDoc)">
      {!taskId ? (
        <Text color="secondary">Elige una tarea en el Board.</Text>
      ) : (
        <Loading state={state}>
          {({task}) => (
            <VStack gap={3}>
              <Text weight="semibold">{task.title}</Text>
              {task.receipts.length === 0 ? (
                <Text color="secondary">Sin recibos.</Text>
              ) : (
                task.receipts.map(receipt => (
                  <Card key={receipt.id} padding={3}>
                    <HStack gap={2} wrap="wrap">
                      <Badge label={receipt.kind} variant="neutral" />
                      <Badge label={receipt.verdict} variant={receipt.verdict === 'accepted' ? 'success' : 'neutral'} />
                      <Badge label={receipt.anchor_state} variant={receipt.anchor_state === 'intact' ? 'neutral' : 'warning'} />
                      <Text size="sm" color="secondary">{receipt.created_at}</Text>
                    </HStack>
                  </Card>
                ))
              )}
            </VStack>
          )}
        </Loading>
      )}
    </Page>
  );
}

const NAV: {key: View; label: string; icon: typeof Squares2X2Icon}[] = [
  {key: 'board', label: 'Board', icon: Squares2X2Icon},
  {key: 'tarea', label: 'Tarea', icon: DocumentTextIcon},
  {key: 'drawer', label: 'Drawer', icon: ArchiveBoxIcon},
  {key: 'inbox', label: 'Inbox', icon: InboxIcon},
  {key: 'fases', label: 'Fases', icon: ChartBarIcon},
  {key: 'revision', label: 'Revisión', icon: CheckBadgeIcon},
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
      case 'tarea': return <TareaView taskId={taskId} />;
      case 'drawer': return <DrawerView />;
      case 'inbox': return <InboxView />;
      case 'fases': return <FasesView />;
      case 'revision': return <RevisionView taskId={taskId} />;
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
