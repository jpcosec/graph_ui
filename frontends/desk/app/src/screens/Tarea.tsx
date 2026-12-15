// Pantalla Tarea: TaskDoc de GET /api/view/task?id=… con gates, recibos (task.receipts)
// y la escritura Avanzar (POST /api/desk/advance, guarda = revision de la vista), más
// lo que el shell vanilla mostraba y la app no: frontmatter, herencia y dependencias
// navegables, átomos, referencias y archivos, y los enlaces a Workbench e Inspect.
import {useState} from 'react';
import {Card} from '@astryxdesign/core/Card';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {Button} from '@astryxdesign/core/Button';
import {Divider} from '@astryxdesign/core/Divider';
import {postJson, useView, type TaskView, type UiConfig} from '../api';
import {
  advanceBlockReason,
  advanceBody,
  advanceConfirmBody,
  evidenceCount,
  formatActionError,
  frontmatterLines,
  holdingGate,
  inspectHref,
  postPath,
  receiptLine,
  shortRevision,
  viewSuffix,
  workbenchHref,
} from '../actions';
import {ActionStatus, AtomList, ConfirmDialog, ExtLink, GateBoxes, List, Loading, NODE_LABEL, Page, PillList, Prose, ReferenceNotice, Section} from './shared';
import type {ScreenProps} from './Board';

type Status = {kind: 'pending' | 'ok' | 'error'; message: string} | null;

export function TareaView({taskId, onReview, open, desk, refreshKey, config, onWritten}: {taskId: string | null; onReview?: () => void; open?: (id: string) => void} & ScreenProps & {onWritten?: () => void}) {
  const state = useView<TaskView>(taskId ? viewSuffix('task', {desk, id: taskId, refresh: refreshKey}) : null);
  const [status, setStatus] = useState<Status>(null);
  const [confirming, setConfirming] = useState(false);
  if (!taskId) {
    return (
      <Page title="Tarea" hint="Work Item Detail · elige una tarea en el Board">
        <Text color="secondary">Ninguna tarea seleccionada.</Text>
      </Page>
    );
  }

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

  const taskLink = (id: string) => (
    open
      ? <Button key={id} size="sm" label={id} variant="secondary" onClick={() => open(id)} />
      : <Text key={id} size="sm" style={{fontFamily: 'monospace'}}>{id}</Text>
  );

  return (
    <Loading state={state}>
      {view => {
        const task = view.task;
        const gate = holdingGate(task);
        const blockReason = advanceBlockReason(task);
        const [evHold, evTotal] = evidenceCount(task);
        return (
          <Page
            title="Tarea"
            hint="Work Item Detail · TaskDoc con su compuerta, evidencia declarada y recibos"
            actions={
              <HStack gap={2} wrap="wrap">
                <ExtLink href={workbenchHref(config, task.id)}>Workbench ↗</ExtLink>
                <ExtLink href={inspectHref(config, task.id)}>Inspeccionar ↗</ExtLink>
                {onReview && <Button label="Revisar" variant="secondary" onClick={onReview} />}
                <Button
                  label={gate ? `Avanzar a ${gate.target}` : 'Avanzar'}
                  isDisabled={blockReason !== null || status?.kind === 'pending'}
                  onClick={() => setConfirming(true)}
                />
              </HStack>
            }>
            <VStack gap={4}>
              <ActionStatus status={status} />
              {blockReason && <Text color="secondary" size="sm">{blockReason}</Text>}
              {task.on_board === false && <Text color="secondary" size="sm">Esta tarea no está en desk/tasks/Board.md.</Text>}
              <ReferenceNotice errors={view.errors} label="esta tarea" />
              <HStack gap={5} vAlign="start">
                <VStack gap={5} width="66%">
                  <Card padding={3}>
                    <Text size="sm" style={{fontFamily: 'monospace', whiteSpace: 'pre-wrap'}}>{frontmatterLines(task).join('\n')}</Text>
                  </Card>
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
                  <Section title="Herencia y dependencias">
                    <VStack gap={2}>
                      <HStack gap={2} wrap="wrap">
                        <Text size="sm" color="secondary">hereda de:</Text>
                        {(task.inherits_from ?? []).length ? (task.inherits_from ?? []).map(taskLink) : <Text size="sm">ninguna</Text>}
                      </HStack>
                      <HStack gap={2} wrap="wrap">
                        <Text size="sm" color="secondary">depende de:</Text>
                        {task.depends_on.length ? task.depends_on.map(taskLink) : <Text size="sm">ninguna</Text>}
                      </HStack>
                    </VStack>
                  </Section>
                  <Section title={`Gates y evidencia · gates ${task.gates_holding}/${task.gates_total} · evidencia ${evHold}/${evTotal}`}><GateBoxes task={task} /></Section>
                  <Section title="Píldoras"><PillList task={task} /></Section>
                  <Section title="Átomos"><AtomList task={task} /></Section>
                  <Section title="Referencias y archivos">
                    <VStack gap={2}>
                      <HStack gap={2} wrap="wrap">
                        <Text size="sm" color="secondary">referencias:</Text>
                        {task.references.length ? task.references.map(ref => <Badge key={ref} label={ref} variant="neutral" />) : <Text size="sm">ninguna</Text>}
                      </HStack>
                      <HStack gap={2} wrap="wrap">
                        <Text size="sm" color="secondary">archivos:</Text>
                        {task.files.length ? task.files.map(file => <Badge key={file} label={file} variant="neutral" />) : <Text size="sm">ninguno</Text>}
                      </HStack>
                    </VStack>
                  </Section>
                  <Section title="Historial del ciclo"><List items={task.history} /></Section>
                </VStack>
                <VStack gap={4} width="34%">
                  <Section title="Nodo actual"><Text>{NODE_LABEL[task.current_node] ?? task.current_node} · {task.status}</Text></Section>
                  <Section title="Tipo"><Text>{task.task_type}</Text></Section>
                  <Section title="Responsable y tags"><List items={task.tags ?? []} /></Section>
                  <Section title="Evidencia declarada">
                    <HStack gap={2} wrap="wrap">
                      {task.closeout.evidence.map(item => (
                        <Badge key={item.gate} label={`${item.gate}: ${item.state}`} variant={item.state === 'holds' ? 'success' : item.state === 'failing' ? 'error' : 'neutral'} />
                      ))}
                    </HStack>
                  </Section>
                  <Section title="Recibos de revisión">
                    {(task.receipts ?? []).length === 0 ? (
                      <Text color="secondary">Sin recibos.</Text>
                    ) : (
                      <VStack gap={2}>
                        {task.receipts.map(receipt => (
                          <Card key={receipt.id} padding={3}>
                            <VStack gap={1}>
                              <HStack gap={2} wrap="wrap">
                                <Badge label={receipt.kind} variant="neutral" />
                                <Badge label={receipt.verdict} variant={receipt.verdict === 'accepted' ? 'success' : 'neutral'} />
                                <Badge label={receipt.anchor_state} variant={receipt.anchor_state === 'intact' ? 'neutral' : 'warning'} />
                                <Text size="sm" color="secondary">{receipt.created_at}</Text>
                              </HStack>
                              <Text size="sm" style={{fontFamily: 'monospace', wordBreak: 'break-all'}}>{receiptLine(receipt)}</Text>
                            </VStack>
                          </Card>
                        ))}
                      </VStack>
                    )}
                  </Section>
                  <Section title="Archivos"><List items={task.files} /></Section>
                  <Text size="sm" color="secondary" style={{fontFamily: 'monospace'}}>revisión {shortRevision(view.revision)}</Text>
                </VStack>
              </HStack>
              <ConfirmDialog
                open={confirming}
                title="Avanzar tarea"
                body={advanceConfirmBody(task, view.revision)}
                okLabel="Avanzar"
                onCancel={() => setConfirming(false)}
                onOk={() => void advance(view)}
              />
            </VStack>
          </Page>
        );
      }}
    </Loading>
  );
}
