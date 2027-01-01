/***************************************************************************
 *                          ParallelSaveStrategy.cs
 *                            -------------------
 *   begin                : May 1, 2002
 *   copyright            : (C) The RunUO Software Team
 *   email                : info@runuo.com
 *
 *   $Id$
 *
 ***************************************************************************/

/***************************************************************************
 *
 *   This program is free software; you can redistribute it and/or modify
 *   it under the terms of the GNU General Public License as published by
 *   the Free Software Foundation; either version 2 of the License, or
 *   (at your option) any later version.
 *
 ***************************************************************************/

using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Threading;
using Server;
using Server.Guilds;

namespace Server
{
    public sealed class ParallelSaveStrategy : SaveStrategy
    {
        public override string Name
        {
            get { return "Parallel"; }
        }

        private int processorCount;

        public ParallelSaveStrategy(int processorCount)
        {
            this.processorCount = processorCount;

            _decayQueue = new Queue<Item>();
        }

        private int GetThreadCount()
        {
            return Math.Min(6, processorCount - 1);
        }

        private SaveMetrics metrics;

        private SequentialFileWriter itemData,
            itemIndex;
        private SequentialFileWriter mobileData,
            mobileIndex;
        private SequentialFileWriter guildData,
            guildIndex;

        private Queue<Item> _decayQueue;

        private Consumer[] consumers;
        private int cycle;

        private volatile bool finished;
        private Exception failure;

        private void CheckWorkers()
        {
            Exception error = Volatile.Read(ref failure);
            if (error != null)
                throw new InvalidOperationException("Parallel serialization failed. Discard the incomplete save.", error);
        }

        public override void Save(SaveMetrics metrics, bool permitBackgroundWrite)
        {
            this.metrics = metrics;

            consumers = new Consumer[GetThreadCount()];
            bool complete = false;
            try
            {
                OpenFiles(permitBackgroundWrite);
                try
                {
                    for (int i = 0; i < consumers.Length; ++i)
                        consumers[i] = new Consumer(this, 256 / BatchSize);

                    Produce(World.Items.Values, itemData, itemIndex);
                    Produce(World.Mobiles.Values, mobileData, mobileIndex);
                    Produce(BaseGuild.List.Values, guildData, guildIndex);

                    finished = true;
                    SaveTypeDatabases();
                }
                finally
                {
                    // Even a failed serializer must release the producer and all other workers.
                    finished = true;
                    foreach (Consumer consumer in consumers)
                        if (consumer != null)
                            consumer.Join();
                }

                CheckWorkers();
                Commit();
                complete = true;
            }
            finally
            {
                // Only byte streams remain after every consumer has joined and the last
                // commit has succeeded. Never transfer a partial serialization.
                if (!complete || !permitBackgroundWrite || !StartClose())
                {
                    CloseFiles();
                    if (complete && permitBackgroundWrite)
                        World.NotifyDiskWriteComplete();
                }
            }
        }

        private bool StartClose()
        {
            try
            {
                Thread closer = new Thread(CloseInBackground);
                closer.IsBackground = true;
                closer.Name = "Native save close";
                closer.Start();
                return true;
            }
            catch (Exception)
            {
                // No closer started. The caller still owns all six streams.
                return false;
            }
        }

        private void CloseInBackground()
        {
            try
            {
                CloseFiles();
            }
            catch (Exception error)
            {
                World.NotifyDiskWriteFailed(error);
                return;
            }

            World.NotifyDiskWriteComplete();
        }

        public override void ProcessDecay()
        {
            while (_decayQueue.Count > 0)
            {
                Item item = _decayQueue.Dequeue();

                if (item.OnDecay())
                {
                    item.Delete();
                }
            }
        }

        private void SaveTypeDatabases()
        {
            SaveTypeDatabase(World.ItemTypesPath, World.m_ItemTypes);
            SaveTypeDatabase(World.MobileTypesPath, World.m_MobileTypes);
        }

        private void SaveTypeDatabase(string path, List<Type> types)
        {
            BinaryFileWriter bfw = new BinaryFileWriter(path, false);

            bfw.Write(types.Count);

            foreach (Type type in types)
            {
                bfw.Write(type.FullName);
            }

            bfw.Flush();

            bfw.Close();
        }

        private void OpenFiles(bool backgroundPages)
        {
            itemData = new SequentialFileWriter(World.ItemDataPath, metrics, true, backgroundPages);
            itemIndex = new SequentialFileWriter(World.ItemIndexPath, metrics, true, backgroundPages);

            mobileData = new SequentialFileWriter(World.MobileDataPath, metrics, true, backgroundPages);
            mobileIndex = new SequentialFileWriter(World.MobileIndexPath, metrics, true, backgroundPages);

            guildData = new SequentialFileWriter(World.GuildDataPath, metrics, true, backgroundPages);
            guildIndex = new SequentialFileWriter(World.GuildIndexPath, metrics, true, backgroundPages);

            WriteCount(itemIndex, World.Items.Count);
            WriteCount(mobileIndex, World.Mobiles.Count);
            WriteCount(guildIndex, BaseGuild.List.Count);
        }

        private void WriteCount(SequentialFileWriter indexFile, int count)
        {
            byte[] buffer = new byte[4];

            buffer[0] = (byte)(count);
            buffer[1] = (byte)(count >> 8);
            buffer[2] = (byte)(count >> 16);
            buffer[3] = (byte)(count >> 24);

            indexFile.Write(buffer, 0, buffer.Length);
        }

        private void CloseFiles()
        {
            Exception error = null;
            foreach (SequentialFileWriter file in new SequentialFileWriter[]
                { itemData, itemIndex, mobileData, mobileIndex, guildData, guildIndex })
            {
                if (file == null)
                    continue;
                try
                {
                    file.Close();
                }
                catch (Exception ex)
                {
                    if (error == null)
                        error = ex;
                }
            }
            if (error != null)
                throw new IOException("Incomplete save. Discard the unfinished generation.", error);
        }

        private const int BatchSize = 32;

        private void Produce<T>(IEnumerable<T> values, SequentialFileWriter data, SequentialFileWriter index)
            where T : class, ISerializable
        {
            ISerializable[] batch = new ISerializable[BatchSize];
            int count = 0;
            foreach (T value in values)
            {
                batch[count++] = value;
                if (count == batch.Length)
                {
                    Send(batch, count, data, index);
                    count = 0;
                }
            }
            if (count > 0)
                Send(batch, count, data, index);
        }

        private void Send(ISerializable[] batch, int count, SequentialFileWriter data, SequentialFileWriter index)
        {
            while (true)
            {
                CheckWorkers();
                for (int i = 0; i < consumers.Length; ++i)
                {
                    Consumer consumer = consumers[cycle++ % consumers.Length];
                    int tail = consumer.tail;
                    if (tail - consumer.head == consumer.buffer.Length)
                        continue;
                    ConsumableEntry block = consumer.buffer[tail % consumer.buffer.Length];
                    Array.Copy(batch, block.Values, count);
                    block.Count = count;
                    block.Data = data;
                    block.Index = index;
                    consumer.tail = tail + 1;
                    return;
                }
                if (!Commit())
                    Thread.Sleep(0);
            }
        }

        // Only the producer assigns file offsets, tests decay, and updates metrics.
        private void OnSerialized(ConsumableEntry block)
        {
            long start = block.Data.Position;
            long position = start;
            for (int i = 0; i < block.Count; ++i)
            {
                ISerializable value = block.Values[i];
                Item item = value as Item;
                int length = block.Lengths[i];
                if (item != null)
                {
                    block.Record(i, item.m_TypeRef, item.Serial, position, length);
                    if (metrics != null)
                        metrics.OnItemSaved(length);
                    if (item.Decays && item.Parent == null && item.Map != Map.Internal &&
                        DateTime.Now > (item.LastMoved + item.DecayTime))
                        _decayQueue.Enqueue(item);
                }
                else
                {
                    Mobile mob = value as Mobile;
                    if (mob != null)
                    {
                        block.Record(i, mob.m_TypeRef, mob.Serial, position, length);
                        if (metrics != null)
                            metrics.OnMobileSaved(length);
                    }
                    else
                    {
                        BaseGuild guild = (BaseGuild)value;
                        block.Record(i, 0, guild.Id, position, length);
                        if (metrics != null)
                            metrics.OnGuildSaved(length);
                    }
                }
                position += length;
            }

            MemoryStream payload = block.Bytes;
            if (position - start != payload.Length)
                throw new InvalidDataException("Incomplete serialization block.");
            block.Data.Write(payload.GetBuffer(), 0, checked((int)payload.Length));
            block.Index.Write(block.IndexBytes, 0, 20 * block.Count);
            payload.SetLength(0);
        }

        private bool Commit()
        {
            bool committed = false;

            for (int i = 0; i < consumers.Length; ++i)
            {
                Consumer consumer = consumers[i];

                while (consumer.head < consumer.done)
                {
                    OnSerialized(consumer.buffer[consumer.head % consumer.buffer.Length]);
                    consumer.head++;

                    committed = true;
                }
            }

            return committed;
        }

        private sealed class ConsumableEntry
        {
            internal readonly ISerializable[] Values = new ISerializable[BatchSize];
            internal readonly int[] Lengths = new int[BatchSize];
            internal readonly byte[] IndexBytes = new byte[20 * BatchSize];
            internal readonly MemoryStream Bytes;
            private readonly BinaryMemoryWriter m_Writer = new BinaryMemoryWriter();
            internal SequentialFileWriter Data, Index;
            internal int Count;

            internal ConsumableEntry()
            {
                Bytes = (MemoryStream)m_Writer.UnderlyingStream;
            }

            internal void Serialize()
            {
                long start = m_Writer.Position;
                for (int i = 0; i < Count; ++i)
                {
                    Values[i].Serialize(m_Writer);
                    long end = m_Writer.Position;
                    Lengths[i] = checked((int)(end - start));
                    start = end;
                }
                m_Writer.Flush();
            }

            internal void Record(int i, int typeCode, int serial, long position, int length)
            {
                int offset = i * 20;
                IndexBytes[offset + 0] = (byte)(typeCode);
                IndexBytes[offset + 1] = (byte)(typeCode >> 8);
                IndexBytes[offset + 2] = (byte)(typeCode >> 16);
                IndexBytes[offset + 3] = (byte)(typeCode >> 24);

                IndexBytes[offset + 4] = (byte)(serial);
                IndexBytes[offset + 5] = (byte)(serial >> 8);
                IndexBytes[offset + 6] = (byte)(serial >> 16);
                IndexBytes[offset + 7] = (byte)(serial >> 24);

                IndexBytes[offset + 8] = (byte)(position);
                IndexBytes[offset + 9] = (byte)(position >> 8);
                IndexBytes[offset + 10] = (byte)(position >> 16);
                IndexBytes[offset + 11] = (byte)(position >> 24);
                IndexBytes[offset + 12] = (byte)(position >> 32);
                IndexBytes[offset + 13] = (byte)(position >> 40);
                IndexBytes[offset + 14] = (byte)(position >> 48);
                IndexBytes[offset + 15] = (byte)(position >> 56);

                IndexBytes[offset + 16] = (byte)(length);
                IndexBytes[offset + 17] = (byte)(length >> 8);
                IndexBytes[offset + 18] = (byte)(length >> 16);
                IndexBytes[offset + 19] = (byte)(length >> 24);
            }
        }

        private sealed class Consumer
        {
            private ParallelSaveStrategy owner;

            public ConsumableEntry[] buffer;
            public int head;
            public volatile int done, tail;

            private Thread thread;

            public Consumer(ParallelSaveStrategy owner, int bufferSize)
            {
                this.owner = owner;

                this.buffer = new ConsumableEntry[bufferSize];

                for (int i = 0; i < this.buffer.Length; ++i)
                {
                    this.buffer[i] = new ConsumableEntry();
                }

                thread = new Thread(Processor);

                thread.Name = "Parallel Serialization Thread";

                thread.Start();
            }

            public void Join()
            {
                thread.Join();
            }

            private void Processor()
            {
                try
                {
                    while (!owner.finished && Volatile.Read(ref owner.failure) == null)
                    {
                        Process();
                        Thread.Sleep(0);
                    }

                    Process();
                }
                catch (Exception ex)
                {
                    Interlocked.CompareExchange(ref owner.failure, ex, null);
                }
            }

            private void Process()
            {
                ConsumableEntry entry;

                while (done < tail && Volatile.Read(ref owner.failure) == null)
                {
                    entry = buffer[done % buffer.Length];

                    entry.Serialize();

                    ++done;
                }
            }
        }
    }
}
