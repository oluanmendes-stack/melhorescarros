import React from 'react';
import { Button } from './ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from './ui/card';
import { GripVertical, Trash2 } from 'lucide-react';

export interface PreferenceRanking {
  quilometragem: number;
  motor: number;
  portas: number;
  ano: number;
}

interface PreferenceRankingProps {
  ranking: PreferenceRanking;
  onRankingChange: (ranking: PreferenceRanking) => void;
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
}

export const PreferenceRankingComponent: React.FC<PreferenceRankingProps> = ({
  ranking,
  onRankingChange,
  isOpen,
  onOpenChange,
}) => {
  const [items, setItems] = React.useState<Array<{ id: keyof PreferenceRanking; label: string; priority: number }>>([
    { id: 'quilometragem', label: 'Quilometragem', priority: ranking.quilometragem },
    { id: 'motor', label: 'Motor', priority: ranking.motor },
    { id: 'portas', label: 'Portas', priority: ranking.portas },
    { id: 'ano', label: 'Ano', priority: ranking.ano },
  ]);

  const [draggedItem, setDraggedItem] = React.useState<number | null>(null);

  const handleDragStart = (index: number) => {
    setDraggedItem(index);
  };

  const handleDragOver = (e: React.DragEvent, index: number) => {
    e.preventDefault();
    if (draggedItem === null || draggedItem === index) return;

    const newItems = [...items];
    const draggedItemContent = newItems[draggedItem];
    newItems.splice(draggedItem, 1);
    newItems.splice(index, 0, draggedItemContent);

    setDraggedItem(index);
    setItems(newItems);
  };

  const handleDragEnd = () => {
    setDraggedItem(null);
    // Update ranking based on new order
    const newRanking: PreferenceRanking = {
      quilometragem: 0,
      motor: 0,
      portas: 0,
      ano: 0,
    };
    items.forEach((item, index) => {
      newRanking[item.id] = items.length - index; // Higher priority for items at top
    });
    onRankingChange(newRanking);
  };

  const resetRanking = () => {
    const defaultRanking: PreferenceRanking = {
      quilometragem: 4,
      motor: 3,
      portas: 2,
      ano: 1,
    };
    const newItems = items.map((item) => ({
      ...item,
      priority: defaultRanking[item.id],
    }));
    setItems(newItems);
    onRankingChange(defaultRanking);
  };

  if (!isOpen) {
    return null;
  }

  return (
    <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle>Preferências de Ranking</CardTitle>
          <CardDescription>
            Reordene para definir importância (topo = mais importante)
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            {items.map((item, index) => (
              <div
                key={item.id}
                draggable
                onDragStart={() => handleDragStart(index)}
                onDragOver={(e) => handleDragOver(e, index)}
                onDragEnd={handleDragEnd}
                className={`flex items-center gap-3 p-3 rounded-lg border-2 cursor-move transition-all ${
                  draggedItem === index
                    ? 'bg-blue-50 border-blue-300 opacity-50'
                    : 'bg-gray-50 border-gray-200 hover:border-blue-300'
                }`}
              >
                <GripVertical className="h-5 w-5 text-gray-400" />
                <span className="flex-1 font-medium">
                  {index + 1}. {item.label}
                </span>
                <span className="text-xs bg-blue-100 text-blue-700 px-2 py-1 rounded">
                  Peso: {items.length - index}
                </span>
              </div>
            ))}
          </div>

          <div className="pt-4 flex gap-2">
            <Button
              variant="outline"
              onClick={resetRanking}
              className="flex-1"
            >
              <Trash2 className="h-4 w-4 mr-2" />
              Resetar
            </Button>
            <Button
              onClick={() => onOpenChange(false)}
              className="flex-1"
            >
              Fechar
            </Button>
          </div>

          <p className="text-xs text-gray-500">
            💡 Arraste os itens para reordenar a importância. O item no topo tem o maior peso.
          </p>
        </CardContent>
      </Card>
    </div>
  );
};
