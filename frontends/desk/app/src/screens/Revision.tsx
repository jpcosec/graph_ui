// Pantalla Revisión: recibos de la tarea seleccionada (task.receipts de la vista task).
import {Card} from '@astryxdesign/core/Card';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {useView, type TaskView} from '../api';
import {receiptLine, viewSuffix} from '../actions';
import type {ScreenProps} from './Board';
import {Loading, Page} from './shared';

export function RevisionView({taskId, desk, refreshKey}: {taskId: string | null} & ScreenProps) {
  const state = useView<TaskView>(taskId ? viewSuffix('task', {desk, id: taskId, refresh: refreshKey}) : null);
  return (
    <Page title="Revisión" hint="Recibos de revisión de la tarea seleccionada (ReviewDoc)">
      {!taskId ? (
        <Text color="secondary">Elige una tarea en el Board.</Text>
      ) : (
        <Loading state={state}>
          {view => (
            <VStack gap={3}>
              <Text weight="semibold">{view.task.title}</Text>
              {view.task.receipts.length === 0 ? (
                <Text color="secondary">Sin recibos.</Text>
              ) : (
                view.task.receipts.map(receipt => (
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
                ))
              )}
            </VStack>
          )}
        </Loading>
      )}
    </Page>
  );
}
