// Pantalla Board: columnas del ciclo de vida sobre GET /api/view/board, con FilterBar.
// Seleccionar una tarjeta abre el inspector (el del shell vanilla: gates con findings,
// píldoras, átomos, evidencia de cierre y Avanzar desde ahí, con confirmación previa).
import {useState} from 'react';
import {Card} from '@astryxdesign/core/Card';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {Button} from '@astryxdesign/core/Button';
import {postJson, useView, type Board, type Card as TaskCard, type TaskView, type UiConfig} from '../api';
import {filterCards, tagOptions} from '../filter';
import {
  advanceBlockReason,
  advanceBody,
  advanceConfirmBody,
  evidenceCount,
  formatActionError,
  holdingGate,
  inspectHref,
  postPath,
  shortRevision,
  viewSuffix,
} from '../actions';
import {ActionStatus, AtomList, ConfirmDialog, ExtLink, GateBoxes, Loading, NODE_LABEL, Page, PillList, ReferenceNotice, Section} from './shared';

export type ScreenProps = {desk?: string; refreshKey?: number; config?: UiConfig | null};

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

function TaskCardView({card, onOpen, onInspect, selected}: {card: TaskCard; onOpen: () => void; onInspect: () => void; selected: boolean}) {
  const tags = card.tags ?? [];
  const owner = card.owner ?? tags.find(tag => tag.startsWith('owner:'))?.slice('owner:'.length);
  const host = card.host ?? tags.find(tag => tag.startsWith('host:'))?.slice('host:'.length);
  const [evHold, evTotal] = evidenceCount(card);
  return (
    <Card padding={3}>
      <VStack gap={2}>
        <Text weight="semibold">{card.title}</Text>
        <HStack gap={2} wrap="wrap">
          <Badge label={card.task_type} variant="neutral" />
          <Badge label={card.status} variant="neutral" />
          <Badge label={`compuerta ${card.gates_holding}/${card.gates_total}`} variant={card.gates_holding > 0 ? 'success' : 'warning'} />
          <Badge label={`evidencia ${evHold}/${evTotal}`} variant="neutral" />
          {owner && <Badge label={`owner:${owner}`} variant="neutral" />}
          {host && <Badge label={`host:${host}`} variant="neutral" />}
          {tags.filter(tag => !tag.startsWith('owner:') && !tag.startsWith('host:')).map(tag => (
            <Badge key={tag} label={tag} variant="neutral" />
          ))}
        </HStack>
        {card.atoms.length > 0 && (
          <HStack gap={2} wrap="wrap">
            {card.atoms.map(atom => <Badge key={atom.id} label={`[[${atom.id}]]`} variant="neutral" />)}
          </HStack>
        )}
        <HStack gap={2}>
          <Button size="sm" label={selected ? 'Inspeccionando' : 'Inspeccionar'} variant={selected ? 'primary' : 'secondary'} onClick={onInspect} />
          <span style={{flex: 1}} />
          <Button size="sm" label="Abrir" variant="secondary" onClick={onOpen} />
        </HStack>
      </VStack>
    </Card>
  );
}

type Status = {kind: 'pending' | 'ok' | 'error'; message: string} | null;

/** Inspector de la tarjeta seleccionada en el Board: lee task?id= y avanza desde ahí (con confirmación). */
function Inspector({taskId, desk, config, onOpen, onClose, onWritten}: {taskId: string; desk?: string; config?: UiConfig | null; onOpen: (id: string) => void; onClose: () => void; onWritten?: () => void}) {
  const state = useView<TaskView>(viewSuffix('task', {desk, id: taskId}));
  const [confirming, setConfirming] = useState(false);
  const [status, setStatus] = useState<Status>(null);

  const advance = async (view: TaskView) => {
    setConfirming(false);
    setStatus({kind: 'pending', message: 'Avanzando…'});
    const {status: code, body} = await postJson(postPath('/api/desk/advance', desk), advanceBody(view.task.id, view.revision));
    if (code === 200) {
      const node = (body as {task?: {current_node?: string}} | null)?.task?.current_node ?? '';
      setStatus({kind: 'ok', message: `Avanzó a ${node}.`});
      state.reload();
      onWritten?.();
      return;
    }
    setStatus({kind: 'error', message: formatActionError(code, body)});
  };

  return (
    <Card padding={4} width={380}>
      <VStack gap={3}>
        <HStack gap={2} vAlign="center">
          <Text size="sm" color="secondary" style={{fontFamily: 'monospace'}}>{taskId}</Text>
          <span style={{flex: 1}} />
          <Button size="sm" label="Cerrar" variant="secondary" onClick={onClose} />
        </HStack>
        <Loading state={state}>
          {view => {
            const task = view.task;
            const gate = holdingGate(task);
            const blockReason = advanceBlockReason(task);
            const [evHold, evTotal] = evidenceCount(task);
            return (
              <VStack gap={3}>
                <Text weight="semibold">{task.title}</Text>
                <Text size="sm" color="secondary">{task.status || 'sin status'} · {task.current_node}{view.next?.phase ? ` · ${view.next.phase}` : ''}</Text>
                {task.goal && <Text size="sm" style={{whiteSpace: 'pre-wrap'}}>{task.goal}</Text>}
                <Button size="sm" label="Abrir documento de la tarea →" variant="secondary" onClick={() => onOpen(task.id)} />
                <ReferenceNotice errors={view.errors} label="esta tarea" />
                <Section title={`Gates · ${task.gates_holding}/${task.gates_total} se cumplen`}><GateBoxes task={task} /></Section>
                <Section title={`Evidencia de cierre · evidencia ${evHold}/${evTotal}`}>
                  <VStack gap={1}>
                    <Text size="sm" color="secondary">declarada: {task.closeout.declared.join(', ') || '—'}</Text>
                    <Text size="sm" color="secondary">encontrada: {(task.closeout.found ?? []).join(', ') || 'nada'}</Text>
                    {task.closeout.evidence.map(item => (
                      <HStack key={item.gate} gap={2} wrap="wrap">
                        <Badge label={`${item.gate}: ${item.state}`} variant={item.state === 'holds' ? 'success' : item.state === 'failing' ? 'error' : 'neutral'} />
                        {(item.evidence ?? []).map((ev, i) => <Text key={i} size="sm" style={{fontFamily: 'monospace'}}>{ev}</Text>)}
                        {(item.findings ?? []).map((finding, i) => (
                          <Text key={i} size="sm" color="secondary">{finding.path ? `${finding.path}: ` : ''}{finding.message}</Text>
                        ))}
                      </HStack>
                    ))}
                    {(task.closeout.alerts ?? []).map((alert, i) => <Text key={i} size="sm" color="secondary">{alert.message}</Text>)}
                  </VStack>
                </Section>
                {view.next && (
                  <Section title={`Qué sigue${view.next.ritual ? ` · ${view.next.ritual}` : ''}`}>
                    <VStack gap={1}>
                      {view.next.next_actions.map((item, i) => <Text key={i} size="sm">{item}</Text>)}
                      {view.next.advance_when.length > 0 && <Text size="sm" color="secondary">Avanza cuando: {view.next.advance_when.join(' ')}</Text>}
                    </VStack>
                  </Section>
                )}
                <Section title="Píldoras"><PillList task={task} /></Section>
                <Section title="Átomos"><AtomList task={task} /></Section>
                <ActionStatus status={status} />
                {blockReason && <Text color="secondary" size="sm">{blockReason}</Text>}
                <HStack gap={2} wrap="wrap">
                  <Button
                    label={gate ? `Avanzar a ${gate.target}` : 'Avanzar'}
                    isDisabled={blockReason !== null || status?.kind === 'pending'}
                    onClick={() => setConfirming(true)}
                  />
                  <ExtLink href={inspectHref(config, task.id)}>Inspeccionar ↗</ExtLink>
                </HStack>
                <Text size="sm" color="secondary" style={{fontFamily: 'monospace'}}>rev {shortRevision(view.revision)}</Text>
                <ConfirmDialog
                  open={confirming}
                  title="Avanzar tarea"
                  body={advanceConfirmBody(task, view.revision)}
                  okLabel="Avanzar"
                  onCancel={() => setConfirming(false)}
                  onOk={() => void advance(view)}
                />
              </VStack>
            );
          }}
        </Loading>
      </VStack>
    </Card>
  );
}

export function BoardView({open, desk, refreshKey, config, onWritten}: {open: (id: string) => void} & ScreenProps & {onWritten?: () => void}) {
  const state = useView<Board>(viewSuffix('board', {desk, refresh: refreshKey}));
  const [active, setActive] = useState<string[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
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
              <ReferenceNotice errors={board.errors} label="el Board" />
              <FilterBar cards={cards} active={active} setActive={setActive} />
              <HStack gap={4} vAlign="start">
                {board.columns.map(column => (
                  <VStack key={column.node} gap={3} width={320}>
                    <HStack gap={2} vAlign="center">
                      <Text weight="semibold">{NODE_LABEL[column.node] ?? column.node}</Text>
                      <Badge label={String(column.count)} variant="neutral" />
                    </HStack>
                    {column.tasks.filter(visible).map(card => (
                      <TaskCardView
                        key={card.id}
                        card={card}
                        selected={selected === card.id}
                        onOpen={() => open(card.id)}
                        onInspect={() => setSelected(card.id)}
                      />
                    ))}
                  </VStack>
                ))}
                {selected && (
                  <Inspector taskId={selected} desk={desk} config={config} onOpen={open} onClose={() => setSelected(null)} onWritten={onWritten} />
                )}
              </HStack>
            </VStack>
          );
        }}
      </Loading>
    </Page>
  );
}
