// Piezas compartidas de las pantallas: Page, estados de carga y prosa/listados.
import type {ReactNode} from 'react';
import {Card} from '@astryxdesign/core/Card';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Layout, LayoutContent, LayoutHeader} from '@astryxdesign/core/Layout';
import {Dialog} from '@astryxdesign/core/Dialog';
import {Button} from '@astryxdesign/core/Button';
import {Badge} from '@astryxdesign/core/Badge';
import {Link} from '@astryxdesign/core/Link';
import type {Card as TaskCard, Loaded, ViewError} from '../api';
import {findingLabel, findingSubjectIsTask} from '../actions';

export const NODE_LABEL: Record<string, string> = {
  'ritual-execution': 'Ejecución',
  'ritual-testing': 'Pruebas',
  'ritual-closeout': 'Cierre',
};

export function Slot({width = '100%', height = 16}: {width?: number | string; height?: number}) {
  return <Card variant="muted" padding={0} width={width} height={height} />;
}

export function Page({title, hint, actions, children}: {title: string; hint: string; actions?: ReactNode; children: ReactNode}) {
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
export function Loading<T>({state, children}: {state: Loaded<T>; children: (data: T) => ReactNode}) {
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

export function Section({title, children}: {title: string; children: ReactNode}) {
  return (
    <VStack gap={2}>
      <Text weight="semibold">{title}</Text>
      {children}
    </VStack>
  );
}

export function Prose({text}: {text?: string}) {
  return text ? <Text style={{whiteSpace: 'pre-wrap'}}>{text}</Text> : <Text color="secondary">—</Text>;
}

export function List({items}: {items: string[]}) {
  if (items.length === 0) return <Text color="secondary">—</Text>;
  return (
    <VStack gap={1}>
      {items.map(item => (
        <Text key={item} size="sm" style={{fontFamily: 'monospace', wordBreak: 'break-all'}}>{item}</Text>
      ))}
    </VStack>
  );
}

/** Enlace externo (Workbench/Inspect) en nueva pestaña, como los del shell vanilla. */
export function ExtLink({href, children}: {href: string; children: string}) {
  return <Link href={href} target="_blank" rel="noopener">{children}</Link>;
}

/** Confirmación previa a una escritura (advance/ack/promote): el diálogo del vanilla, en Astryx. */
export function ConfirmDialog({open, title, body, okLabel, onCancel, onOk}: {open: boolean; title: string; body: string; okLabel: string; onCancel: () => void; onOk: () => void}) {
  return (
    <Dialog isOpen={open} onOpenChange={(v: boolean) => { if (!v) onCancel(); }} width={440}>
      <VStack gap={3} padding={2}>
        <Text weight="semibold">{title}</Text>
        <Text size="sm">{body}</Text>
        <HStack gap={2}>
          <span style={{flex: 1}} />
          <Button label="Cancelar" variant="secondary" onClick={onCancel} />
          <Button label={okLabel} onClick={onOk} />
        </HStack>
      </VStack>
    </Dialog>
  );
}

/** Referencias que no resuelven en una vista (errores con causa), como `referenceNotice` del vanilla. */
export function ReferenceNotice({errors, label}: {errors?: ViewError[]; label: string}) {
  if (!errors?.length) return null;
  return (
    <Card padding={3}>
      <VStack gap={1}>
        <Text weight="semibold">{errors.length} {errors.length === 1 ? 'referencia no resuelve' : 'referencias no resuelven'} en {label}</Text>
        {errors.map((item, i) => (
          <Text key={i} size="sm" color="secondary" style={{fontFamily: 'monospace'}}>{item.reference}{item.task ? ` (${item.task})` : ''}: {item.cause}</Text>
        ))}
      </VStack>
    </Card>
  );
}

/** Gates con condición y findings (nivel, código, qué), como las cajas del inspector vanilla. */
export function GateBoxes({task}: {task: TaskCard}) {
  if (!task.gates.length) return <Text color="secondary">No hay transiciones que salgan de este nodo.</Text>;
  return (
    <VStack gap={2}>
      {task.gates.map(gate => (
        <Card key={gate.relation_type} padding={3}>
          <VStack gap={1}>
            <HStack gap={2} wrap="wrap">
              <Badge label={gate.holds ? 'se cumple' : 'pendiente'} variant={gate.holds ? 'success' : 'warning'} />
              <Text size="sm">{gate.relation_type} → {NODE_LABEL[gate.target] ?? gate.target}</Text>
            </HStack>
            <Text size="sm" color="secondary">Condición: {gate.condition || 'sin condición'}</Text>
            {(gate.findings ?? []).map((finding, i) => (
              <Text key={i} size="sm" color="secondary">
                <Badge label={findingLabel(finding.level)} variant={finding.level === 'error' ? 'error' : 'neutral'} />{' '}
                <span style={{fontFamily: 'monospace'}}>{finding.code}</span>
                {!findingSubjectIsTask(finding.subject, task.id) && <> <span style={{fontFamily: 'monospace'}}>{finding.subject}</span></>} {finding.what ?? ''}
              </Text>
            ))}
          </VStack>
        </Card>
      ))}
    </VStack>
  );
}

/** Píldoras de la tarea (qué / cuándo / cómo no), agrupando las del Board aparte. */
export function PillList({task}: {task: TaskCard}) {
  if (!task.pills.length) return <Text color="secondary">Sin pills enlazadas.</Text>;
  const render = (pill: TaskCard['pills'][number]) => (
    <Card key={pill.id} padding={3}>
      <VStack gap={1}>
        <Text size="sm" weight="semibold" style={{fontFamily: 'monospace'}}>{pill.id}</Text>
        <Text size="sm">{pill.title}</Text>
        {pill.what && <Text size="sm" color="secondary">qué: {pill.what}</Text>}
        {pill.when && <Text size="sm" color="secondary">cuándo: {pill.when}</Text>}
        {pill.how_not && <Text size="sm" color="secondary">cómo no: {pill.how_not}</Text>}
      </VStack>
    </Card>
  );
  const boardPills = task.pills.filter(p => p.source === 'board');
  return (
    <VStack gap={2}>
      {task.pills.filter(p => p.source !== 'board').map(render)}
      {boardPills.length > 0 && <Text size="sm" color="secondary">{boardPills.length} pills del Board:</Text>}
      {boardPills.map(render)}
    </VStack>
  );
}

/** Átomos enlazados: id, pregunta, título y respuesta (conocimiento durable). */
export function AtomList({task}: {task: TaskCard}) {
  if (!task.atoms.length) return <Text color="secondary">Sin átomos enlazados.</Text>;
  return (
    <VStack gap={2}>
      {task.atoms.map(atom => (
        <Card key={atom.id} padding={3}>
          <VStack gap={1}>
            <Text size="sm" weight="semibold" style={{fontFamily: 'monospace'}}>{`[[${atom.id}]]`}</Text>
            {atom.question && <Text size="sm" color="secondary">{atom.question}</Text>}
            <Text size="sm" weight="semibold">{atom.title}</Text>
            {atom.answer && <Prose text={atom.answer} />}
          </VStack>
        </Card>
      ))}
    </VStack>
  );
}

/** Mensaje de una escritura (advance/ack/promote): éxito o el error de deskops. */
export function ActionStatus({status}: {status: {kind: 'pending' | 'ok' | 'error'; message: string} | null}) {
  if (!status) return null;
  return (
    <Card padding={3}>
      <Text color={status.kind === 'error' ? undefined : 'secondary'} role={status.kind === 'error' ? 'alert' : 'status'}>
        {status.message}
      </Text>
    </Card>
  );
}
