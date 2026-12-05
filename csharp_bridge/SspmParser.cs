using System;
using System.Collections.Generic;
using System.IO;
using System.Text;

namespace RhythiaFinder.Parser
{
    public enum SspmDifficulty : byte
    {
        Unrated = 0,
        Easy = 1,
        Medium = 2,
        Hard = 3,
        Logic = 4,
        Tasukete = 5
    }

    public struct SspmNote
    {
        public float X { get; set; }
        public float Y { get; set; }
        public uint TimeMs { get; set; }

        public SspmNote(float x, float y, uint timeMs)
        {
            X = x;
            Y = y;
            TimeMs = timeMs;
        }
    }

    public class SspmMapData
    {
        public string MapId { get; set; } = string.Empty;
        public string MapName { get; set; } = string.Empty;
        public string SongName { get; set; } = string.Empty;
        public List<string> Mappers { get; set; } = new();
        public SspmDifficulty Difficulty { get; set; } = SspmDifficulty.Unrated;
        public ushort Version { get; set; } = 2;
        public bool IsQuantum { get; set; } = false;
        public byte[] CoverBytes { get; set; } = Array.Empty<byte>();
        public byte[] AudioBytes { get; set; } = Array.Empty<byte>();
        public List<SspmNote> Notes { get; set; } = new();
    }

    /// <summary>
    /// High-performance C# / Godot 4 compatible reader for Sound Space Plus / Rhythia map files (.sspm v1 & v2).
    /// </summary>
    public static class SspmParser
    {
        private static readonly byte[] MagicSignature = { 0x53, 0x53, 0x2B, 0x6D }; // "SS+m"

        public static SspmMapData Parse(string filePath)
        {
            using var stream = File.OpenRead(filePath);
            return Parse(stream);
        }

        public static SspmMapData Parse(Stream stream)
        {
            using var reader = new BinaryReader(stream, Encoding.UTF8, leaveOpen: true);

            // Read & check signature
            byte[] sig = reader.ReadBytes(4);
            if (sig.Length < 4 || sig[0] != MagicSignature[0] || sig[1] != MagicSignature[1] ||
                sig[2] != MagicSignature[2] || sig[3] != MagicSignature[3])
            {
                throw new InvalidDataException("Invalid SSPM signature: expected 'SS+m'.");
            }

            ushort version = reader.ReadUInt16();
            if (version != 1 && version != 2)
            {
                throw new NotSupportedException($"Unsupported SSPM version: {version}");
            }

            // Reserve bytes
            if (version == 2)
                reader.ReadBytes(4);
            else
                reader.ReadBytes(2);

            var map = new SspmMapData { Version = version };

            // Map ID (16-bit length prefixed)
            ushort idLen = reader.ReadUInt16();
            map.MapId = Encoding.UTF8.GetString(reader.ReadBytes(idLen));

            // Map Name
            ushort nameLen = reader.ReadUInt16();
            map.MapName = Encoding.UTF8.GetString(reader.ReadBytes(nameLen));

            // Song Name
            ushort songLen = reader.ReadUInt16();
            map.SongName = Encoding.UTF8.GetString(reader.ReadBytes(songLen));

            // Mappers (comma or list)
            ushort mapperCount = reader.ReadUInt16();
            for (int i = 0; i < mapperCount; i++)
            {
                ushort mLen = reader.ReadUInt16();
                map.Mappers.Add(Encoding.UTF8.GetString(reader.ReadBytes(mLen)));
            }

            // Difficulty
            byte diffByte = reader.ReadByte();
            map.Difficulty = Enum.IsDefined(typeof(SspmDifficulty), diffByte)
                ? (SspmDifficulty)diffByte
                : SspmDifficulty.Unrated;

            return map;
        }
    }
}
