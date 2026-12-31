/***************************************************************************
 *                           SequentialFileWriter.cs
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
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Threading;

namespace Server
{
    public sealed class SequentialFileWriter : Stream
    {
        private FileStream fileStream;
        private FileQueue fileQueue;

        private AsyncCallback writeCallback;
        private readonly WaitCallback startPage;

        private SaveMetrics metrics;

        private readonly bool forceFlush;
        private Exception writeFailure;

        public SequentialFileWriter(string path, SaveMetrics metrics)
            : this(path, metrics, false)
        {
        }

        internal SequentialFileWriter(string path, SaveMetrics metrics, bool keepCached, bool backgroundPages = false)
        {
            if (path == null)
            {
                throw new ArgumentNullException("path");
            }

            this.metrics = metrics;

            // Retain pages for the immediate recovery copy. The queue must drain
            // and the OS must flush the completed file before the disk signal.
            forceFlush = keepCached && FileOperations.Concurrency == 1;
            if (forceFlush)
                fileStream = new FileStream(path, FileMode.Create, FileAccess.Write, FileShare.None,
                    FileOperations.BufferSize, FileOptions.SequentialScan | FileOptions.Asynchronous);
            else
                fileStream = FileOperations.OpenSequentialStream(path, FileMode.Create, FileAccess.Write, FileShare.None);

            if (forceFlush && backgroundPages)
                startPage = new WaitCallback(StartPage);

            fileQueue = new FileQueue(Math.Max(1, FileOperations.Concurrency), FileCallback);
        }

        public override long Position
        {
            get { return fileQueue.Position; }
            set { throw new InvalidOperationException(); }
        }

        private void FileCallback(FileQueue.Chunk chunk)
        {
            // A file extension can block even before BeginWrite returns. The queue
            // owns one active page until its callback commits, including queued starts.
            if (startPage != null)
            {
                try
                {
                    if (ThreadPool.QueueUserWorkItem(startPage, chunk))
                        return;
                }
                catch (NotSupportedException)
                {
                    // No work item was accepted. Start the same page here.
                }
            }

            StartPage(chunk);
        }

        private void StartPage(object state)
        {
            FileQueue.Chunk chunk = (FileQueue.Chunk)state;
            if (FileOperations.AreSynchronous)
            {
                try
                {
                    fileStream.Write(chunk.Buffer, chunk.Offset, chunk.Size);
                    if (metrics != null)
                        metrics.OnFileWritten(chunk.Size);
                }
                catch (Exception ex)
                {
                    Interlocked.CompareExchange(ref writeFailure, ex, null);
                }
                finally
                {
                    chunk.Commit();
                }
            }
            else
            {
                if (writeCallback == null)
                {
                    writeCallback = this.OnWrite;
                }

                try
                {
                    fileStream.BeginWrite(chunk.Buffer, chunk.Offset, chunk.Size, writeCallback, chunk);
                }
                catch (Exception ex)
                {
                    Interlocked.CompareExchange(ref writeFailure, ex, null);
                    chunk.Commit();
                }
            }
        }

        private void OnWrite(IAsyncResult asyncResult)
        {
            FileQueue.Chunk chunk = asyncResult.AsyncState as FileQueue.Chunk;

            try
            {
                fileStream.EndWrite(asyncResult);
                if (metrics != null)
                    metrics.OnFileWritten(chunk.Size);
            }
            catch (Exception ex)
            {
                Interlocked.CompareExchange(ref writeFailure, ex, null);
            }
            finally
            {
                // Release pending buffers even on failure. The owner reports the error after drain.
                chunk.Commit();
            }
        }

        public override void Write(byte[] buffer, int offset, int size)
        {
            fileQueue.Enqueue(buffer, offset, size);
        }

        public override void Flush()
        {
            fileQueue.Flush();
            if (writeFailure != null)
                throw new IOException("Native page write failed.", writeFailure);
            fileStream.Flush();
        }

        protected override void Dispose(bool disposing)
        {
            if (fileStream != null)
            {
                try
                {
                    Flush();
                    if (forceFlush)
                        fileStream.Flush(true);
                }
                finally
                {
                    fileQueue.Dispose();
                    fileQueue = null;
                    fileStream.Close();
                    fileStream = null;
                }
            }

            base.Dispose(disposing);
        }

        public override bool CanRead
        {
            get { return false; }
        }

        public override bool CanSeek
        {
            get { return false; }
        }

        public override bool CanWrite
        {
            get { return true; }
        }

        public override long Length
        {
            get { return this.Position; }
        }

        public override int Read(byte[] buffer, int offset, int count)
        {
            throw new InvalidOperationException();
        }

        public override long Seek(long offset, SeekOrigin origin)
        {
            throw new InvalidOperationException();
        }

        public override void SetLength(long value)
        {
            fileStream.SetLength(value);
        }
    }
}
