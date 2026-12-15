// Piezas compartidas de las pantallas: Page, estados de carga y prosa/listados.
import type {ReactNode} from 'react';
import {Card} from '@astryxdesign/core/Card';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Layout, LayoutContent, LayoutHeader} from '@astryxdesign/core/Layout';
import type {Loaded} from '../api';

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
