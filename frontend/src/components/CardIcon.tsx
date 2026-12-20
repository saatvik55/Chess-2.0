import {
  CloudFog,
  Coins,
  Crosshair,
  Dices,
  Eye,
  FastForward,
  Shield,
  Siren,
} from "lucide-react";
import type { CardId } from "../types";

export function CardIcon({ cardId, className = "h-7 w-7" }: { cardId: CardId; className?: string }) {
  switch (cardId) {
    case "tax_collector":
      return <Coins className={className} />;
    case "double_tap":
      return <FastForward className={className} />;
    case "bodyguard":
      return <Shield className={className} />;
    case "bait":
      return <Crosshair className={className} />;
    case "smoke_bomb":
      return <CloudFog className={className} />;
    case "x_ray":
      return <Eye className={className} />;
    case "gaslight_signal":
      return <Siren className={className} />;
    case "loaded_dice":
      return <Dices className={className} />;
    default:
      return null;
  }
}
