using Server.Custom.Confictura;

namespace Server.Gumps
{
    // Compatibility entry point for staff control 14.
    public class StartStopBrittram : SettlementInvasionPanel
    {
        public StartStopBrittram(Mobile from)
            : base(from, 14)
        {
        }
    }
}
