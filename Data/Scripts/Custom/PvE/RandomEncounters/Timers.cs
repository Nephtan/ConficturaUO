//------------------------------------------------------------------------------
///  <summary>
///
///  </summary>
//------------------------------------------------------------------------------
using System;
using System.Collections;
using System.Globalization;
using System.IO;
using System.Xml;
//------------------------------------------------------------------------------
using Server;
using Server.Accounting;
using Server.Engines.XmlSpawner2;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;
using Server.Regions;
using Server.Targeting;

//------------------------------------------------------------------------------
namespace Server.Misc
{
    //------------------------------------------------------------------------------
    //  Encounter Timer: determines the pace at which random encounters occur...
    //--------------------------------------------------------------------------
    public class EncounterTimer : Timer
    {
        string m_RegionType;
        float m_Interval;

        public EncounterTimer(string regionType, float interval)
            : base(
                TimeSpan.FromSeconds(RandomEncounterEngine.Delay),
                TimeSpan.FromSeconds(interval)
            )
        {
            m_RegionType = regionType;
            m_Interval = interval;
        }

        protected override void OnTick()
        {
            RandomEncounterEngine.GenerateEncounters(m_RegionType);
        }
    }

    //--------------------------------------------------------------------------
    //  Reinitialize Timer: checks periodically to see if the config file has
    //     been written; reinitializes system if it has.
    //--------------------------------------------------------------------------
    public class ReinitializeTimer : Timer
    {
        private DateTime m_lastWriteTime;

        public ReinitializeTimer()
            : base(TimeSpan.FromSeconds(0), TimeSpan.FromSeconds(15))
        {
            m_lastWriteTime = File.GetLastWriteTime(RandomEncounterEngine.EncountersFile);
        }

        protected override void OnTick()
        {
            DateTime checkTime = File.GetLastWriteTime(RandomEncounterEngine.EncountersFile);

            if (checkTime > m_lastWriteTime)
            {
                if (RandomEncounterEngine.Debug)
                    Console.WriteLine("RandomEncounters: rereading encounters file");

                RandomEncounterEngine.Stop();

                RandomEncounterEngine.Initialize();

                m_lastWriteTime = checkTime;
            }
        }
    }

    //--------------------------------------------------------------------------
    //  DeleteTimer -- exists to spin down encounters so that the world
    //    doesn't overflow
    //--------------------------------------------------------------------------
    public class DeleteTimer : Timer
    {
        public DeleteTimer(float delay, float stride)
            : base(TimeSpan.FromSeconds(delay), TimeSpan.FromSeconds(stride)) { }

        protected override void OnTick()
        {
            if (RandomEncounterEngine.Debug)
                Console.Write("\n****RandomEncounters: Running Cleaner... ");

            ArrayList removeList = new ArrayList();

            foreach (XmlAttachment attachment in XmlAttach.AllAttachments.Values)
            {
                if (attachment is XmlDateCount)
                {
                    XmlDateCount xmlDate = (XmlDateCount)attachment;
                    if (xmlDate.Deleted || xmlDate.Name != "RandomEncountersCreated")
                        continue;

                    long then = xmlDate.Date.Ticks;
                    long now = DateTime.Now.Ticks;
                    long elapsed = (now - then) / 10000000;

                    // the timer doesn't sweep encounters that aren't in the cleanup window

                    if (elapsed < RandomEncounterEngine.Cleanup)
                    {
                        //Console.WriteLine("Object too new {0} for cleanup; skipping", elapsed );
                        continue;
                    }

                    // now we'll inspect the actual encounter object

                    object o = xmlDate.AttachedTo;

                    if (o == null)
                    // can happen because xmlattach uses lazy evaluation to
                    // cleanup the deletes
                    {
                        continue;
                    }

                    //Console.WriteLine("Object {0} has been around for {1} ", o, elapsed);

                    // Ownership wins over age, including immovable items inside a backpack.
                    if (HasOtherOwner(o))
                        removeList.Add(new object[2] { xmlDate, null });
                    else if (!(o is Mobile) || ((Mobile)o).Combatant == null)
                    {
                        if (MaybeRemove(xmlDate, o))
                            removeList.Add(new object[2] { xmlDate, o });
                    }
                }

                //------------------------------------------------------------------
                //  Below following code is a small optimization to keep a big sweep
                //  from causing a lag spike. Basically, it will offset the sweep work
                //  in time in the server, giving the server 1/10th of a second breathers
                //  in the sweep work.
                //------------------------------------------------------------------
                //  not quite right because of the possibility of first 250 attachmnts
                //  being not xmldates.... would never do the work.

                //if( nIterations > 250 )
                //{
                //    DeleteTimer workoff = new DeleteTimer( .10F, 0 );
                //    workoff.Start();
                //    break;
                //}
            }

            int nDetached = 0;
            int nDeleted = 0;

            foreach (object[] arr in removeList)
            {
                XmlDateCount xmlDate = (XmlDateCount)arr[0];
                object o = arr[1];

                if (xmlDate.Deleted || xmlDate.Name != "RandomEncountersCreated")
                    continue;

                if (o != null && xmlDate.AttachedTo != o)
                    continue;

                // Earlier deletes may have changed another queued object's parent or controller.
                if (o is Mobile && ((Mobile)o).Combatant != null)
                    continue;

                if (o != null && !HasOtherOwner(o))
                {
                    if (o is Item)
                    {
                        Item i = (Item)o;

                        nDeleted++;

                        i.Delete();
                    }

                    if (o is Mobile)
                    {
                        Mobile m = (Mobile)o;

                        nDeleted++;

                        m.Delete();
                    }

                    XmlAttach.Defrag(o);
                }

                nDetached++;
                xmlDate.Delete();
                XmlAttach.AllAttachments.Remove(xmlDate.Serial.Value);
            }

            if (RandomEncounterEngine.Debug)
                Console.WriteLine(" detached = {0}; deleted = {1}", nDetached, nDeleted);

            if (Interval.Ticks == 0)
                Stop();
        }

        private static bool HasOtherOwner(object o)
        {
            Item item = o as Item;
            if (item != null)
            {
                for (Item ancestor = item; ancestor != null; ancestor = ancestor.Parent as Item)
                {
                    if (ancestor.Deleted || ancestor.IsLockedDown || ancestor.IsSecure ||
                        ancestor.Spawner != null || ancestor.Parent is Mobile)
                        return true;
                }
                return false;
            }

            Mobile mobile = o as Mobile;
            if (mobile == null || mobile.Deleted || mobile.Player || mobile is PlayerMobile ||
                mobile.Account != null || mobile.NetState != null || mobile.Spawner != null)
                return true;

            BaseCreature creature = mobile as BaseCreature;
            if (creature == null)
                return false;

            IMount mount = creature as IMount;
            return creature.Owners.Count > 0 || creature.Controlled || creature.ControlMaster != null ||
                creature.Summoned || creature.SummonMaster != null || creature.IsStabled || creature.IsBonded ||
                creature.SpawnerID > 0 || (mount != null && mount.Rider != null) ||
                creature is Server.Custom.Confictura.CloneOfflinePlayerCharacters.CharacterClone ||
                creature is HenchmanArcher || creature is HenchmanFighter || creature is HenchmanWizard ||
                creature is HenchmanMonster || creature is HenchmanFamiliar;
        }

        private bool MaybeRemove(XmlDateCount xmlDate, object o)
        {
            if (RandomEncounterEngine.CleanupGrace == 0)
                return true;

            Point3D loc = o is Mobile ? ((Mobile)o).Location : ((Item)o).GetWorldLocation();

            IPooledEnumerable eable = null;

            if (o is Mobile)
            {
                Mobile m = (Mobile)o;

                if (m.Map == null)
                    return true;

                eable = m.Map.GetClientsInRange(loc, 18);
            }
            else
            {
                Item i = (Item)o;

                if (i.Map == null)
                    return true;

                eable = i.Map.GetClientsInRange(loc, 18);
            }

            try
            {
                foreach (NetState state in eable)
                {
                    if (state.Mobile != null && state.Mobile.AccessLevel > AccessLevel.Player)
                        continue;

                    if (xmlDate.Count < RandomEncounterEngine.CleanupGrace)
                    {
                        xmlDate.Count += 1;
                        return false;
                    }
                }
            }
            finally
            {
                eable.Free();
            }

            return true;
        }
    }
    //public class DeleteEncounterTimer : Timer
    //{
    //    ArrayList           m_Objects;
    //
    //    public DeleteEncounterTimer( float cleanup, ArrayList objects ) :
    //        base(
    //            TimeSpan.FromSeconds( cleanup ),
    //            TimeSpan.FromSeconds( 0 )
    //            )
    //    {
    //        m_Objects = objects;
    //    }
    //
    //    protected override void OnTick()
    //    {
    //        ArrayList       saveList = new ArrayList();
    //
    //        foreach( object o in m_Objects )
    //        {
    //            if( o is Mobile )
    //            {
    //                Mobile m = (Mobile) o;
    //
    //                if (o is BaseCreature)
    //                {
    //                    BaseCreature c = (BaseCreature) o;
    //
    //                    if (c.Owners.Count > 0)
    //                    {
    //                        //Console.WriteLine("Skipping deletion of mobile {0} because it is tame.", m);
    //                        continue;
    //                    }
    //                }
    //
    //                if( m.Combatant == null ) m.Delete();
    //                else saveList.Add( o );
    //            }
    //            else if( o is Item )
    //            {
    //                Item i = (Item) o;
    //                i.Delete();
    //            }
    //        }
    //
    //        if (saveList.Count == 0) Stop();
    //
    //        else m_Objects = saveList;
    //    }
    //}
    //------------------------------------------------------------------------------
} // namespace Server.Misc
//------------------------------------------------------------------------------
