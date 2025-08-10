/**
 * VTT (WebVTT) Parser for Video Captions
 * 
 * This module parses .vtt files and provides caption data with timestamps
 * for synchronization with video playback.
 */

class VTTParser {
    constructor() {
        this.captions = [];
        this.currentIndex = 0;
    }

    /**
     * Parse VTT content and extract captions with timestamps
     * @param {string} vttContent - Raw VTT file content
     * @returns {Array} Array of caption objects with start, end, and text
     */
    parseVTT(vttContent) {
        this.captions = [];
        
        if (!vttContent || typeof vttContent !== 'string') {
            console.error('Invalid VTT content provided');
            return [];
        }

        // Split content into lines and remove empty lines
        const lines = vttContent.split('\n').filter(line => line.trim() !== '');
        
        // Skip WEBVTT header
        let lineIndex = 0;
        if (lines[0].trim().toUpperCase() === 'WEBVTT') {
            lineIndex = 1;
        }

        let currentCaption = null;
        
        while (lineIndex < lines.length) {
            const line = lines[lineIndex].trim();
            
            // Check if line contains timestamp (HH:MM:SS.mmm --> HH:MM:SS.mmm)
            if (this.isTimestampLine(line)) {
                // Save previous caption if exists
                if (currentCaption && currentCaption.text.trim()) {
                    this.captions.push(currentCaption);
                }
                
                // Parse timestamp
                const timestamps = this.parseTimestamp(line);
                currentCaption = {
                    start: timestamps.start,
                    end: timestamps.end,
                    text: ''
                };
            } else if (currentCaption && line !== '') {
                // Add text to current caption
                if (currentCaption.text) {
                    currentCaption.text += ' ' + line;
                } else {
                    currentCaption.text = line;
                }
            }
            
            lineIndex++;
        }
        
        // Add the last caption
        if (currentCaption && currentCaption.text.trim()) {
            this.captions.push(currentCaption);
        }

        console.log(`Parsed ${this.captions.length} captions from VTT file`);
        return this.captions;
    }

    /**
     * Check if a line contains timestamp information
     * @param {string} line - Line to check
     * @returns {boolean} True if line contains timestamp
     */
    isTimestampLine(line) {
        // Pattern: HH:MM:SS.mmm --> HH:MM:SS.mmm
        const timestampPattern = /^\d{2}:\d{2}:\d{2}\.\d{3}\s*-->\s*\d{2}:\d{2}:\d{2}\.\d{3}$/;
        return timestampPattern.test(line);
    }

    /**
     * Parse timestamp line and convert to seconds
     * @param {string} timestampLine - Line containing timestamps
     * @returns {Object} Object with start and end times in seconds
     */
    parseTimestamp(timestampLine) {
        const parts = timestampLine.split('-->');
        if (parts.length !== 2) {
            throw new Error('Invalid timestamp format');
        }

        return {
            start: this.timeToSeconds(parts[0].trim()),
            end: this.timeToSeconds(parts[1].trim())
        };
    }

    /**
     * Convert timestamp string (HH:MM:SS.mmm) to seconds
     * @param {string} timeString - Time string in HH:MM:SS.mmm format
     * @returns {number} Time in seconds
     */
    timeToSeconds(timeString) {
        const parts = timeString.split(':');
        if (parts.length !== 3) {
            throw new Error('Invalid time format');
        }

        const hours = parseInt(parts[0], 10);
        const minutes = parseInt(parts[1], 10);
        const secondsParts = parts[2].split('.');
        const seconds = parseInt(secondsParts[0], 10);
        const milliseconds = parseInt(secondsParts[1] || '0', 10);

        return hours * 3600 + minutes * 60 + seconds + milliseconds / 1000;
    }

    /**
     * Get caption at specific time
     * @param {number} currentTime - Current video time in seconds
     * @returns {Object|null} Caption object or null if no caption at that time
     */
    getCaptionAtTime(currentTime) {
        for (let i = 0; i < this.captions.length; i++) {
            const caption = this.captions[i];
            if (currentTime >= caption.start && currentTime <= caption.end) {
                return {
                    ...caption,
                    index: i
                };
            }
        }
        return null;
    }

    /**
     * Get all captions
     * @returns {Array} Array of all captions
     */
    getAllCaptions() {
        return this.captions;
    }

    /**
     * Get caption count
     * @returns {number} Total number of captions
     */
    getCaptionCount() {
        return this.captions.length;
    }

    /**
     * Clear all captions
     */
    clear() {
        this.captions = [];
        this.currentIndex = 0;
    }
}

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = VTTParser;
} else {
    // Browser environment
    window.VTTParser = VTTParser;
} 