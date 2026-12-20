using Server.Custom.Confictura;

namespace Server.Gumps
{
    // Compatibility entry point for staff control 15.
    public class StartStopMinoctram : SettlementInvasionPanel
    {
        public StartStopMinoctram(Mobile from)
            : base(from, 15)
        {
        }
    }
}
