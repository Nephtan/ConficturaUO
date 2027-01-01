using Server.Custom.Confictura;

namespace Server.Gumps
{
    // Compatibility entry point for staff control 19.
    public class StartStopVespertram : SettlementInvasionPanel
    {
        public StartStopVespertram(Mobile from)
            : base(from, 19)
        {
        }
    }
}
