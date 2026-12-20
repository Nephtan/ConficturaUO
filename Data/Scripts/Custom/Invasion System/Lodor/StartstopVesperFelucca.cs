using Server.Custom.Confictura;

namespace Server.Gumps
{
    // Compatibility entry point for staff control 6.
    public class StartStopVesperfel : SettlementInvasionPanel
    {
        public StartStopVesperfel(Mobile from)
            : base(from, 6)
        {
        }
    }
}
