// Pantalla Tarea: TaskDoc de GET /api/view/task?id=… con gates, recibos (task.receipts)
// y la escritura Avanzar (POST /api/desk/advance, guarda = revision de la vista).
import {useState} from 'react';
import {Card} from '@astryxdesign/core/Card';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {Button} from '@astryxdesign/core/Button';
import {Divider} from '@astryxdesign/core/Divider';
import {postJson, useView, type TaskView} from '../api';
import {advanceBlockReason, advanceBody, formatActionError, holdingGate, receiptLine} from '../actions';
import {ActionStatus, List, Loading, NODE_LABEL, Page, Prose, Section} from './shared';

type Status = {kind: 'pending' | 'ok' | 'error'; message: string} | null;

export function TareaView({taskId, onReview}: {taskId: string | null; onReview?: () => void}) {
  const state = useView<TaskView>(taskId ? `task?id=${encodeURIComponent(taskId)}` : null);
  const [status, setStatus] = useState<Status>(null);
  if (!taskId) {
    return (
      <Page title="Tarea" hint="Work Item Detail · elige una tarea en el Board">
        <Text color="secondary">Ninguna tarea seleccionada.</Text>
      </Page>
    );
  }

  const advance = async (view: TaskView) => {
    setStatus({kind: 'pending', message: 'Avanzando…'});
    const {status: code, body} = await postJson('/api/desk/advance', advanceBody(view.task.id, view.revision));
    if (code === 200) {
      const node = (body as {task?: {current_node?: string}} | null)?.task?.current_node ?? '';
      setStatus({kind: 'ok', message: `Avanzó a ${node}.`});
      state.reload();
      return;
    }
    setStatus({kind: 'error', message: formatActionError(code, body)});
  };

  return (
    <Loading state={state}>
      {view => {
        const task = view.task;
        const gate = holdingGate(task);
        const blockReason = advanceBlockReason(task);
        return (
          <Page
            title="Tarea"
            hint="Work Item Detail · TaskDoc con su compuerta, evidencia declarada y recibos"
            actions={
              <HStack gap={2}>
                {onReview && <Button label="Revisar" variant="secondary" onClick={onReview} />}
                <Button
                  label={gate ? `Avanzar a ${gate.target}` : 'Avanzar'}
                  isDisabled={blockReason !== null || status?.kind === 'pending'}
                  onClick={() => void advance(view)}
                />
              </HStack>
            }>
            <VStack gap={4}>
              <ActionStatus status={status} />
              {blockReason && <Text color="secondary" size="sm">{blockReason}</Text>}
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
                      {task.gates.map(g => (
                        <VStack key={g.relation_type} gap={1}>
                          <HStack gap={2}>
                            <Badge label={g.holds ? 'se cumple' : 'retenida'} variant={g.holds ? 'success' : 'warning'} />
                            <Text size="sm">{g.relation_type} → {NODE_LABEL[g.target] ?? g.target}</Text>
                          </HStack>
                          {(g.findings ?? []).map(finding => (
                            <Text key={finding.code} size="sm" color="secondary">{finding.code}</Text>
                          ))}
                        </VStack>
                      ))}
                    </VStack>
                  </Card>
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
                  <Section title="Pills"><List items={task.pills.map(p => p.title)} /></Section>
                  <Section title="Archivos"><List items={task.files} /></Section>
                </VStack>
              </HStack>
            </VStack>
          </Page>
        );
      }}
    </Loading>
  );
}
