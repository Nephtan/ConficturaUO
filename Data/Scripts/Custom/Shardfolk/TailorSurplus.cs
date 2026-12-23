// Use surplus cloth after the normal garment order.
using System;
using Server.Items;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static partial class TextileWork
    {
        internal static bool ReadyForMarket(ResidentMobile body, ResidentRecord person)
        {
            if (person == null || body == null || body.Backpack == null)
                return false;
            if (person.Job != "Crafter" || person.Trade != "Tailoring")
                return true;

            // A previous unsold parcel keeps its own title. Attendance still checks
            // the ordinary access, offer, need, receipt and item rules.
            foreach (Item item in body.Backpack.Items)
                if (item is Bandage && Parcel(body, person, item, item.Amount))
                    return true;

            if (body.Backpack.GetAmount(typeof(Cloth)) == 0)
                return false;
            ResidentEconomy.StreetOffer bid = ResidentEconomy.DressingRequest(body, person, DateTime.UtcNow);
            Cloth input = Input(body, person, bid == null ? Errands.DressingTarget : bid.Units);
            if (input == null)
                return false;
            WorkLot material = person.Lots.Find(l => l.Serial == input.Serial);
            if (material == null)
                return false;

            // The material must be left over from the ordinary
            // cloth recipe. A previous garment cannot qualify a newly woven bolt.
            foreach (WorkLot output in person.Lots)
            {
                if (!WorkLots.Crafted(output) || output.Type != typeof(Bandana).FullName ||
                    output.MadeUtc <= material.MadeUtc || output.MadeUtc > DateTime.UtcNow.Ticks ||
                    output.Units != 1 || !WorkLots.Held(body, output))
                    continue;
                Item garment = World.FindItem(output.Serial);
                if (!IssuedPiece.Recorded(person, garment) && garment.GetType() == typeof(Bandana))
                    return true;
            }
            return false;
        }
    }
}
