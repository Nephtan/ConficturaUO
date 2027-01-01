using Server.Custom.Confictura;

namespace Server.Gumps
{
    // Compatibility entry point for staff control 12.
    public class StartStopMaginciafel : SettlementInvasionPanel
    {
        public StartStopMaginciafel(Mobile from)
            : base(from, 12)
        {
        }
    }
}
