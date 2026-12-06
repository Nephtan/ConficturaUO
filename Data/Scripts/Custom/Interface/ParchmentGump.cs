using Server.Gumps;

namespace Server.Custom.Confictura
{
    public abstract class ParchmentGump : Gump
    {
        protected const string Sepia = "#63331D";
        protected const int LocalizedInk = 0x1883;
        protected const string Ink = "#35251B";

        protected ParchmentGump(int x, int y) : base(x, y)
        {
        }

        protected void AddInk(int x, int y, int width, string color, string text)
        {
            AddHtml(x, y, width, 22, "<BASEFONT COLOR=" + color + ">" + Utility.FixHtml(text) + "</BASEFONT>", false, false);
        }

        protected void AddParchment(int width, int height, string title)
        {
            AddPage(0);
            AddBackground(0, 0, width, height, 9380);
            AddHtml(36, 38, width - 112, 26, "<BASEFONT COLOR=#582D1D><B>" + title + "</B></BASEFONT>", false, false);
        }
    }
}
