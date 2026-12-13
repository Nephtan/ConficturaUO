using System;
using System.Collections;
using Server;

namespace Knives.Chat3
{
    public class Public : Channel
    {
        public Public()
            : base("Public")
        {
            Commands.Add("chat");
            Commands.Add("c");
            NewChars = true;

            Register(this);
        }

        protected override void SendChannelText(Mobile from, Data recipient, string message, bool listening)
        {
            if (recipient.Mobile.NetState == null)
                return;

            if (Style == ChatStyle.Regional && from.Region != null)
                message = "[" + Server.Misc.Worlds.GetRegionName(from.Map, from.Location) + "] " + message;

            if (listening)
                message = "(Global) " + message;

            // Global Chat message 57 expects a role character before the displayed sender name.
            Mobile languageSource = String.IsNullOrEmpty(from.Language) ? null : from;
            recipient.Mobile.Send(new Server.Engines.Chat.ChatMessagePacket(languageSource, 57, "1" + from.RawName, message));
        }
    }
}
